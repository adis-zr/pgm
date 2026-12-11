"""One immutable request plan consumed by isolated execution workers.

QueryProblem is the filter/meaning boundary; policy and physical subplanners
produce instructions; workers consume instructions without running selection.
Adaptive methods may plan a later stage after a checked reduction/observation.
Such a stage retains the same original query and global proof obligations.
"""
from dataclasses import dataclass
import hashlib
import json

from .features import PlanningRefused

SCHEMA = 'pgm.execution-plan/1'


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


@dataclass(frozen=True, slots=True)
class PlannedAttempt:
    body: str
    fingerprint: str

    @classmethod
    def create(cls, problem, policy, choice):
        body = _encode(dict(schema=SCHEMA, problem=problem.fingerprint,
                            policy=policy, instruction=choice))
        return cls(body, hashlib.sha256(body.encode()).hexdigest())

    def packet(self):
        return _encode(dict(body=self.body, fingerprint=self.fingerprint))

    @classmethod
    def from_packet(cls, packet):
        try:
            raw = json.loads(packet)
            body, fingerprint = raw['body'], raw['fingerprint']
            if not isinstance(body, str) or hashlib.sha256(body.encode()).hexdigest() != fingerprint:
                raise ValueError('execution plan digest mismatch')
            data = json.loads(body)
            if data['schema'] != SCHEMA or not isinstance(data['instruction'], dict):
                raise ValueError('invalid execution plan instruction')
            return cls(body, fingerprint)
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError('invalid execution plan: ' + str(error)) from error

    def consume(self, problem, *, backend, route, policy, configuration=None):
        data = json.loads(self.body)
        instruction = data['instruction']
        if (data.get('problem') != problem.fingerprint or data.get('policy') != policy
                or instruction.get('backend') != backend
                or instruction.get('structural_route') != route
                or (configuration is not None and configuration != instruction.get('configuration'))):
            raise ValueError('executor disagrees with its query-bound plan')
        config = instruction.get('configuration')
        if isinstance(config, dict) and 'joint_field' in config:
            from .fields import validate
            validate(problem, instruction, policy, worker=True)
        return config


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    problem: str
    attempts: tuple[PlannedAttempt, ...]
    fingerprint: str
    metadata_bytes: int

    @classmethod
    def create(cls, problem, policy, choices, *, retained_bytes=0):
        attempts = []
        charged = 4096
        for choice in choices:
            attempt = PlannedAttempt.create(problem, policy, choice)
            # Payload, encoded transport and worker reconstruction coexist.
            charged += 8192 + 8 * len(attempt.body.encode())
            if retained_bytes + problem.descriptor_charge_bytes + charged > problem.memory_bytes:
                raise PlanningRefused('MEMORY', 'executable request plan exceeds remaining metadata headroom')
            attempts.append(attempt)
        attempts = tuple(attempts)
        fingerprint = hashlib.sha256((problem.fingerprint + ''.join(a.fingerprint for a in attempts)).encode()).hexdigest()
        return cls(problem.fingerprint, attempts, fingerprint, charged)

    def choices(self):
        for attempt in self.attempts:
            instruction = json.loads(attempt.body)['instruction']
            instruction['_execution_plan'] = attempt.packet()
            instruction['execution_plan_fingerprint'] = attempt.fingerprint
            yield instruction

    def record(self):
        return dict(schema=SCHEMA, fingerprint=self.fingerprint, problem=self.problem,
                    attempts=len(self.attempts), metadata_bytes=self.metadata_bytes,
                    flow=['filter', 'plan', 'execute'],
                    obligations='original query, evidence, global mass and requested guarantees',
                    subplans='checked physical schedules produced before their numerical execution')
