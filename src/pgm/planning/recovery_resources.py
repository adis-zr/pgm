"""Recovery representation and workspace decisions made before execution.

These are named array/metadata bounds, not an allocator or elapsed-time proof.
They preserve the shared executor's existing arithmetic and live-array bound.
The owner still enforces the request memory ceiling and absolute deadline.
"""
from dataclasses import dataclass
from hashlib import sha256
from math import prod

from .arithmetic import recovery_arithmetic
from .computation import PlanRefused


@dataclass(frozen=True, slots=True)
class RecoveryWorkItem:
    index: int
    targets: tuple
    dense_bytes: int


def recovery_inventory(blocks, live, cards, ranks, targets=None):
    """One physical recovery order for block and quotient PAC construction.

    Boundaries/global weights are not removed when a block has no demand.
    Ties retain source order. Recovery targets follow the bound reverse trace.
    """
    items=[]
    for i,(block,component) in enumerate(zip(blocks,live)):
        selected=tuple(sorted((v for v in component.interior if targets is None or v in targets),
                              key=ranks.__getitem__,reverse=True))
        items.append(RecoveryWorkItem(i,selected,block.M.size*sum(cards[v] for v in selected)*8))
    return tuple(sorted(items,key=lambda item:item.dense_bytes))


@dataclass(frozen=True, slots=True)
class SharedRecoveryLayout:
    program: object
    source_ranges: tuple
    arithmetic: object
    nmul: int
    nsum: int
    max_union: int
    bytes_per_sample: int
    fixed_workspace_bytes: int
    columns: tuple
    fingerprint: str

    def identity(self):
        return (self.program, self.source_ranges, str(self.arithmetic.dtype),
            self.arithmetic.range_bits, self.arithmetic.itemsize, self.arithmetic.wider,
            self.nmul, self.nsum, self.max_union, self.bytes_per_sample,
            self.fixed_workspace_bytes, self.columns)

    def bind(self, scopes, ranges, cards, order, targets):
        expected = tuple(v for v in order if targets is None or v in targets)
        if (sha256(repr(self.identity()).encode()).hexdigest() != self.fingerprint
                or tuple(map(tuple, scopes)) != self.program.source_scopes
                or tuple(ranges) != self.source_ranges or tuple(order) != self.program.order
                or expected != self.program.targets
                or any(cards[v] != c for v,c in self.program.cards)):
            raise PlanRefused('INVALID_PLAN', 'shared recovery layout changed after admission')


def shared_layout(program, ranges, cards, *, poll=lambda: None):
    """Price a previously compiled tape without copying or evaluating factors."""
    ranges = tuple(ranges)
    # FT permits signed log-range bounds for unnormalized positive mantissas.
    # Preserve that representation and the executor's existing preflight sum.
    if len(ranges) != program.source_count or any(type(r) is not int for r in ranges):
        raise PlanRefused('INVALID_PLAN', 'invalid shared source ranges')
    arithmetic = recovery_arithmetic(ranges, cards, program.order)
    cols = tuple((x,a) for x in program.targets for a in range(cards[x]))
    live = [(prod(cards[u] for u in sc), r, None) for sc,r in zip(program.source_scopes,ranges)]
    nfac = sum(t[0] for t in live); values = list(live)+[None]*len(program.steps)
    msgs=[]; steps=[]; nmul=nsum=0; mu=1; forward=0
    for op in program.steps:
        poll(); bucket=[values[i] for i in op.input_ids]; k=len(bucket)
        rstat=sum(t[1] for t in bucket if t[1] is not None)
        if rstat > arithmetic.range_bits:
            raise PlanRefused('ARITHMETIC', 'shared block preflight: range bits exceed admitted format')
        nmul += 2*(k+1); nsum += cards[op.var]+op.volume; mu=max(mu,op.volume)
        for t in bucket:
            if t[2] is not None: msgs[t[2]]['consumed']=op.index
        msgs.append(dict(size=op.output_volume,created=op.index,consumed=None))
        values[op.output_id]=(op.output_volume,None,len(msgs)-1)
        steps.append((op.index,k,op.volume,op.var))
        forward=max(forward,nfac+sum(m['size'] for m in msgs)+2*op.volume)
    reverse=0; msg_total=sum(m['size'] for m in msgs)
    for si,k,volume,v in reversed(steps):
        poll()
        crossing=sum(m['size'] for m in msgs if m['created']<=si and (m['consumed'] is None or m['consumed']>si))
        reverse=max(reverse,nfac+msg_total+crossing+(2*k+5)*volume+cards[v])
    per_sample=arithmetic.itemsize*(max(forward,reverse)+len(cols)+6*len(ranges)+16)
    fixed=(16<<10)+(1<<10)*(len(ranges)+6*len(steps)+len(cols))
    identity=(program,ranges,str(arithmetic.dtype),arithmetic.range_bits,
              arithmetic.itemsize,arithmetic.wider,nmul,nsum,mu,per_sample,fixed,cols)
    return SharedRecoveryLayout(program,ranges,arithmetic,nmul,nsum,mu,per_sample,fixed,cols,
        sha256(repr(identity).encode()).hexdigest())


@dataclass(frozen=True, slots=True)
class RecoveryContinuation:
    index: int
    dense_bytes: int
    shared_admitted: bool
    dense_required: bool
    minimum_batch_bytes: int | None
    shared_refusal: str | None

    def construction_deadline(self, soft, hard):
        from .lifecycle import construction_deadline
        return construction_deadline(soft,hard,fallback_admitted=not self.dense_required)


@dataclass(frozen=True, slots=True)
class RecoveryResourcePlan:
    continuations: tuple
    metadata_bytes: int
    required_dense_bytes: int
    certificate_per_draw: int
    batch_cap: int

    def batch_layout(self, requested, layouts, *, coordinates, separator_variables):
        """Select batch/chunk sizes from the admitted active representations."""
        if type(requested) is not int or requested<1:
            raise PlanRefused('INVALID_PLAN','invalid requested batch')
        cert=coordinates*8*7+16*separator_variables
        if not 0<=cert<=self.certificate_per_draw:
            raise PlanRefused('INVALID_PLAN','batch inventory exceeds the planned query')
        allowed={c.index for c in self.continuations if c.shared_admitted}
        layouts=tuple(layouts)
        if any(index not in allowed for index,_ in layouts):
            raise PlanRefused('INVALID_PLAN','unadmitted shared continuation')
        fixed=max((l.fixed_workspace_bytes for _,l in layouts),default=0)
        per_draw=max((l.bytes_per_sample for _,l in layouts),default=0)
        batch=requested
        while batch>1 and batch*cert+fixed+per_draw>self.batch_cap: batch//=2
        if batch*cert+fixed+per_draw>self.batch_cap:
            raise PlanRefused('MEMORY','one draw exceeds the admitted batch allowance')
        chunk=max(1,min(batch,(self.batch_cap-batch*cert-fixed)//max(1,per_draw)))
        return batch,chunk,per_draw,fixed

    def record(self):
        return dict(schema='pgm.recovery-resources/1', metadata_bytes=self.metadata_bytes,
            required_dense_bytes=self.required_dense_bytes, certificate_per_draw=self.certificate_per_draw,
            batch_cap=self.batch_cap, decisions=[dict(index=c.index,dense_bytes=c.dense_bytes,
                shared_admitted=c.shared_admitted,dense_required=c.dense_required,
                minimum_batch_bytes=c.minimum_batch_bytes,shared_refusal=c.shared_refusal)
                for c in self.continuations],
            rule='an unavailable shared continuation makes fitting dense construction mandatory; the absolute compute deadline is unchanged')


def plan_recovery_resources(options, *, coordinates, separator_variables, retained_cap, batch_cap):
    """Reserve mandatory representations before allowing optional construction.

    Options are (index, dense output bytes, shared layout or None, refusal).
    Using the largest fixed workspace across all options is conservative even
    when the largest per-draw workspace belongs to another block.
    """
    if any(type(x) is not int or x<0 for x in (coordinates,separator_variables,retained_cap,batch_cap)):
        raise PlanRefused('INVALID_PLAN','invalid recovery resource contract')
    options=tuple(options)
    seen=set()
    for index,dense,layout,refusal in options:
        if (type(index) is not int or index<0 or index in seen
                or type(dense) is not int or dense<0):
            raise PlanRefused('INVALID_PLAN','invalid or duplicate recovery output')
        seen.add(index)
    cert=coordinates*8*7+16*separator_variables
    fixed=max((layout.fixed_workspace_bytes for _,_,layout,_ in options if layout is not None),default=0)
    metadata=sum(layout.program.metadata_bytes for _,_,layout,_ in options if layout is not None)
    metadata += (4096+256*len(options)) if options else 0
    decisions=[]; required=0
    for index,dense,layout,refusal in options:
        if type(index) is not int or type(dense) is not int or dense<0:
            raise PlanRefused('INVALID_PLAN','invalid recovery output size')
        minimum=None if layout is None else cert+fixed+layout.bytes_per_sample
        admitted=minimum is not None and minimum<=batch_cap
        if not admitted:
            required+=dense
        decisions.append(RecoveryContinuation(index,dense,admitted,not admitted,minimum,
            refusal if layout is None else None if admitted else 'one draw and shared workspace exceed batch allowance'))
    if metadata+required>retained_cap:
        raise PlanRefused('MEMORY','mandatory dense recovery and plan metadata exceed retained allowance')
    return RecoveryResourcePlan(tuple(decisions),metadata,required,cert,batch_cap)


@dataclass(frozen=True, slots=True)
class RecoveryReusePlan:
    """One request's cap-independent responses, retained across table revisions.

    The response values and their error enclosures depend on the original blocks
    and question, not the proposal. The executor must recompute proposal/global
    numerical widening and create a fresh statistical certificate on every use.
    """
    identity: tuple
    retained_bytes: int
    fingerprint: str

    def verify(self, problem, binding, cards, separator, columns):
        identity=(problem,tuple(sorted((k,str(v)) for k,v in binding.items())),
                  tuple(cards),tuple(separator),tuple(columns),self.retained_bytes)
        if identity!=self.identity or sha256(repr(identity).encode()).hexdigest()!=self.fingerprint:
            raise PlanRefused('INVALID_PLAN','retained query responses changed binding')

    def record(self):
        return dict(schema='pgm.recovery-reuse/1',problem=self.identity[0],
                    retained_bytes=self.retained_bytes,fingerprint=self.fingerprint,
                    scope='one request; numerical response enclosures only; no samples or certificate state')


def plan_recovery_reuse(problem, binding, cards, separator, columns, *, payload_bytes, byte_cap):
    metadata=4096+256*len(columns)+512*len(cards)
    retained=payload_bytes+metadata
    if payload_bytes<0 or retained>byte_cap:
        raise PlanRefused('MEMORY','retained query-response bundle exceeds allowance')
    identity=(problem,tuple(sorted((k,str(v)) for k,v in binding.items())),
              tuple(cards),tuple(separator),tuple(columns),retained)
    return RecoveryReusePlan(identity,retained,sha256(repr(identity).encode()).hexdigest())
