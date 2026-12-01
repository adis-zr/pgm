"""Requested A-bit iteration preserves native arithmetic, counters and global mass.

These are small complete streams, not deadline-selected partial prefixes or
performance tests. The legacy four-counter ABI is the arithmetic reference;
independent rational enumeration and explicit operation formulas remain separate.
"""
from functools import lru_cache
from fractions import Fraction as F
from itertools import product
import ctypes as C
import struct
import time

import pytest

from pgm.algorithms.structural import stream_float


@pytest.fixture(scope='module')
def native():
    deadline=time.monotonic()+60
    lib=stream_float._load_verified(stream_float.build(deadline),deadline)
    doubles=C.POINTER(C.c_double);words=C.POINTER(C.c_uint64)
    signature=[C.c_int,C.c_int,doubles,doubles,doubles,C.c_double,doubles,words,doubles,words,words]
    lib.stream_run.argtypes=signature;lib.stream_run.restype=C.c_int
    lib.stream_run_query.argtypes=signature+[C.POINTER(C.c_uint8)];lib.stream_run_query.restype=C.c_int
    return lib


def sources(m,n,variant='positive'):
    phi=[F(2+(i*5)%13,17) for i in range(2*m)]
    rho=[F(3+(i*7)%11,19) for i in range(2*n)]
    psi=[F(1+(i*11)%16,23) for i in range(4*m*n)]
    if variant=='zeros':
        if m:phi[1]=F(0)
        if psi:psi[-1]=F(0)
    elif variant=='zero_mass':
        assert m
        phi[:2]=[F(0),F(0)]
    elif variant!='positive':raise ValueError(variant)
    return phi,rho,psi


def call(native,m,n,values,mask=None,*,deadline=None,null_mask=False):
    phi,rho,psi=values
    arrays=[(C.c_double*max(1,len(row)))(*map(float,row)) for row in (phi,rho,psi)]
    before=[bytes(array) for array in arrays]
    slots=max(1,m+n)
    nums=(C.c_double*slots)(*([7.25]*slots));exps=(C.c_uint64*slots)(*([123]*slots))
    z=C.c_double(7.25);ez=C.c_uint64(123)
    projected=mask is not None or null_mask
    counts=(C.c_uint64*(7 if projected else 4))(*([123]*(7 if projected else 4)))
    args=(m,n,*arrays,time.monotonic()+30 if deadline is None else deadline,nums,exps,C.byref(z),C.byref(ez),counts)
    selected=None if null_mask else (C.c_uint8*len(mask))(*mask) if projected else None
    status=native.stream_run_query(*args,selected) if projected else native.stream_run(*args)
    assert [bytes(array) for array in arrays]==before
    return dict(status=status,z=z.value,ez=ez.value,nums=list(nums)[:m+n],exps=list(exps)[:m+n],counts=list(counts))


def bits(value):
    return struct.pack('=d',value)


@lru_cache(maxsize=None)
def exact_raw(m,n,variant):
    phi,rho,psi=sources(m,n,variant);z=F(0);numerators=[F(0)]*(m+n)
    for states in product((0,1),repeat=m+n):
        weight=F(1)
        for i in range(m):weight*=phi[2*i+states[i]]
        for j in range(n):weight*=rho[2*j+states[m+j]]
        for i in range(m):
            for j in range(n):weight*=psi[4*(i*n+j)+2*states[i]+states[m+j]]
        z+=weight
        for variable,state in enumerate(states):
            if state:numerators[variable]+=weight
    return z,numerators


def expected_counts(m,n,selected=None):
    total=1<<m
    unary_base=1<<(max(1,m)-1).bit_length()
    pair_base=1<<m.bit_length()  # next power of two at least m+1
    global_mults=(unary_base-1)+2*n*(pair_base-1)
    global_mults+=(total-1)*((unary_base.bit_length()-1)+2*n*(pair_base.bit_length()-1))+n*total
    global_adds=(n+1)*total;updates=(2*n+1)*(total-1)
    if selected is None:
        return [total,global_adds+(m*(total//2) if m else 0)+n*total,
                global_mults+3*n*total,updates]
    aa=[v for v in selected if v<m];bb=[v-m for v in selected if v>=m]
    recover=(len(aa)*(total//2) if m else 0)+len(bb)*total
    numerator=2*len(bb)*total
    suffix=(n-1-min(bb))*total if bb else 0
    return [total,global_adds+recover,global_mults+numerator+suffix,updates,recover,numerator,suffix]


MASKS=((0,),(3,),(0,2,3),(4,),(7,),(8,),(4,6,8),(0,3,5,8),(),tuple(range(9)))


@pytest.mark.parametrize('selected',MASKS)
@pytest.mark.parametrize('variant',['positive','zeros'])
def test_raw_requested_numerators_keep_bits_exponents_and_exact_operation_counts(native,selected,variant):
    m,n=4,5;values=sources(m,n,variant)
    full=call(native,m,n,values);masked=call(native,m,n,values,[int(i in selected) for i in range(m+n)])
    assert full['status']==masked['status']==0
    assert full['counts']==expected_counts(m,n)
    assert masked['counts']==expected_counts(m,n,selected)
    assert bits(full['z'])==bits(masked['z']) and full['ez']==masked['ez']
    assert full['counts'][0]==masked['counts'][0]==1<<m
    assert full['counts'][3]==masked['counts'][3]
    exact_z,exact_nums=exact_raw(m,n,variant)
    unit=F(1,1<<53)
    assert exact_z>0
    assert (1-unit)**masked['ez']*exact_z<=F(masked['z'])<=(1+unit)**masked['ez']*exact_z
    for variable in range(m+n):
        if variable not in selected:
            assert bits(masked['nums'][variable])==bits(0.0) and masked['exps'][variable]==0
            continue
        assert bits(full['nums'][variable])==bits(masked['nums'][variable])
        assert full['exps'][variable]==masked['exps'][variable]
        delta=(masked['exps'][variable]+masked['ez'])*unit
        ratio=F(masked['nums'][variable])/F(masked['z'])
        assert (1-delta)*ratio<=exact_nums[variable]/exact_z<=ratio/(1-delta)
    # Explicit-full projected ABI still omits its final unused suffix multiply.
    # Public explicit-full queries instead select the unchanged legacy ABI.
    assert full['counts'][1]-masked['counts'][1]==(m*((1<<m)//2)+n*(1<<m))-masked['counts'][4]
    assert full['counts'][2]-masked['counts'][2]==3*n*(1<<m)-sum(masked['counts'][5:])


@pytest.mark.parametrize('m,n,selected',[(0,3,()),(0,3,(0,2)),(1,2,(0,)),(6,7,(5,)),(6,7,(0,2,5))])
def test_empty_and_last_conditioned_bit_boundaries_complete_without_ctz_zero(native,m,n,selected):
    values=sources(m,n)
    full=call(native,m,n,values);masked=call(native,m,n,values,[int(i in selected) for i in range(m+n)])
    assert full['status']==masked['status']==0
    assert masked['counts']==expected_counts(m,n,selected)
    assert bits(full['z'])==bits(masked['z']) and full['ez']==masked['ez']
    for variable in selected:
        assert bits(full['nums'][variable])==bits(masked['nums'][variable])
        assert full['exps'][variable]==masked['exps'][variable]


@pytest.mark.parametrize('selected',[(),(0,),(3,4)])
def test_empty_or_partial_mask_never_omits_zero_global_source_work(native,selected):
    m,n=4,5;values=sources(m,n,'zero_mass')
    full=call(native,m,n,values);masked=call(native,m,n,values,[int(i in selected) for i in range(m+n)])
    assert full['status']==masked['status']==0
    assert full['z']==masked['z']==0 and full['ez']==masked['ez']
    assert masked['counts']==expected_counts(m,n,selected)
    assert exact_raw(m,n,'zero_mass')[0]==0
    assert all(value==0 for value in masked['nums'])


@pytest.mark.parametrize('bad_index',[0,3,4,8])
def test_every_invalid_mask_byte_is_rejected_before_native_output_commit(native,bad_index):
    mask=[0]*9;mask[bad_index]=2
    result=call(native,4,5,sources(4,5),mask)
    assert result['status']==7
    assert result['z']==7.25 and result['ez']==123
    assert result['nums']==[7.25]*9 and result['exps']==[123]*9 and result['counts']==[123]*7


def test_missing_mask_expired_entry_and_unsafe_shift_dimension_refuse_without_output(native):
    assert call(native,4,5,sources(4,5),null_mask=True)['status']==7
    result=call(native,4,5,sources(4,5),[1]*9,deadline=time.monotonic()-1)
    assert result['status']==2 and result['counts']==[123]*7
    result=call(native,63,0,([],[],[]),[0]*63)
    assert result['status']==3 and result['counts']==[123]*7


def model(variant):
    value=dict(cards=[2]*7,evidence={},factors=[
        dict(scope=(b,a),values=[F(1+(j*7+a*3+b)%13,17) for j in range(4)])
        for a in range(3) for b in range(3,7)])
    value['factors'].append(dict(scope=(1,),values=[F(2,7),F(5,7)]))
    if variant=='zeros':value['factors'][-1]['values']=[F(1),F(0)]
    elif variant=='evidence':value['evidence']={6:1}
    elif variant!='positive':raise ValueError(variant)
    return value


def enumeration(model):
    z=F(0);rows=[[F(0)]*card for card in model['cards']]
    for states in product(*(range(card) for card in model['cards'])):
        if any(states[v]!=state for v,state in model['evidence'].items()):continue
        weight=F(1)
        for factor in model['factors']:
            index=0
            for variable in factor['scope']:index=index*model['cards'][variable]+states[variable]
            weight*=factor['values'][index]
        z+=weight
        for variable,state in enumerate(states):rows[variable][state]+=weight
    return z,rows


@pytest.mark.parametrize('variant',['positive','zeros','evidence'])
def test_public_projection_uses_original_coordinates_after_axis_and_evidence_binding(native,variant):
    source=model(variant);queries=(0,1,2,6)
    full=stream_float.solve(source,deadline=time.monotonic()+30)
    projected=stream_float.solve(source,deadline=time.monotonic()+30,query_variables=queries)
    exact_z,numerators=enumeration(source)
    assert exact_z>0
    for variable in range(len(source['cards'])):
        if variable not in queries:
            assert projected['intervals'][variable] is None and projected['points'][variable] is None
        else:
            assert projected['intervals'][variable]==full['intervals'][variable]
            assert projected['points'][variable]==full['points'][variable]
            for state,(low,high) in enumerate(projected['intervals'][variable]):
                assert low<=numerators[variable][state]/exact_z<=high
    for key in ('configurations','tree_updates','source_entries_validated','source_conversions_checked','sliced_entries'):
        assert projected['stats'][key]==full['stats'][key]
    for left,right in zip(full['certificate']['components'],projected['certificate']['components']):
        assert bits(left['normalizer_float'])==bits(right['normalizer_float'])
        assert left['normalizer_exponent']==right['normalizer_exponent']


def test_none_and_explicit_full_public_query_keep_legacy_certificate_and_counters(native):
    source=model('positive')
    full=stream_float.solve(source,deadline=time.monotonic()+30)
    explicit=stream_float.solve(source,deadline=time.monotonic()+30,query_variables=tuple(reversed(range(7))))
    assert full['certificate']==explicit['certificate']
    assert full['intervals']==explicit['intervals'] and full['points']==explicit['points']
    assert 'query_projection' not in explicit['stats']
    for key in ('configurations','adds','mults','tree_updates','native_allocation_bound_bytes','native_event_counter_bound'):
        assert full['stats'][key]==explicit['stats'][key]


@pytest.mark.parametrize('queries',[(),(0,)])
def test_unqueried_disconnected_contradiction_still_refuses_global_mass(native,queries):
    source=dict(cards=[2,2,2],evidence={},factors=[
        dict(scope=(1,),values=[1,0]),dict(scope=(2,),values=[1,0]),
        dict(scope=(2,1),values=[0,1,1,0])])
    assert enumeration(source)[0]==0
    with pytest.raises(ValueError,match='zero mass'):
        stream_float.solve(source,deadline=time.monotonic()+30,query_variables=queries)
