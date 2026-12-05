"""Check deadline continuation from a completed checkpoint's structured record."""


def deadline_preserved_checkpoint(mechanism):
    completed = mechanism.get('checkpoints_completed', 0)
    declared = mechanism.get('checkpoints_declared', 0)
    checkpoints = mechanism.get('checkpoints') or []
    plan = (mechanism.get('checkpoint_plan') or {}).get('plan') or []
    certificate = mechanism.get('certificate') or {}
    if not (0 < completed < declared == len(plan) and len(checkpoints) == completed):
        return False
    last = checkpoints[-1]
    if not (last.get('completed') is True and last.get('index') == completed
            and last.get('N') == certificate.get('N') == plan[completed - 1]):
        return False
    interrupted = mechanism.get('checkpoint_interrupted')
    stop = mechanism.get('sampling_stop')
    if interrupted is None:
        return stop == f'work allowance reached before checkpoint {completed + 1}'
    return (interrupted.get('index') == completed + 1
            and type(interrupted.get('steps_done')) is int
            and last['N'] <= interrupted['steps_done'] < plan[completed]
            and bool(interrupted.get('reason'))
            and stop == f'work clock expired inside checkpoint {completed + 1}')
