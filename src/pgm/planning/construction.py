"""Resource admission for a complete mini-bucket construction and PAC workspace.

The optional paid host probe is supplied as a numerical operation. Only this
planner compares plans or chooses a cap. Numerical construction consumes the
returned program and never retries a different grouping on its own.
"""
from math import inf

def plan_mini_bucket_resources(scopes, cards, mb_cap, base_bytes, deadline, construction_deadline,
                               *, usable_bytes, recovery_bytes, batch_bytes, cap_ladder,
                               compile_program, measure_rate, clock):
    """Price one tape against memory and the owned construction window.

    The cap ladder is unchanged. Large constructions additionally use a paid
    host probe; a finite resource forecast can decline a cap before allocation.
    Numerical deadlines, checks and confidence contracts remain authoritative.
    """
    from pgm.planning.elimination import dense_traffic
    tried = []; rate = None
    cutoff = deadline if construction_deadline is None else min(deadline, construction_deadline)
    caps = [mb_cap] + [c for c in cap_ladder if c < mb_cap]
    for cap_try in caps:
        pl = compile_program(scopes, cards, cap_try, deadline)
        construct_peak = base_bytes + pl['metadata_bytes'] + pl['forward_bytes'] + pl['peak_step_bytes']
        pac_peak = base_bytes + pl['metadata_bytes'] + pl['log_bytes'] + pl['sampler_row_bytes'] + min(recovery_bytes, 1 << 62) + batch_bytes
        fits_memory = construct_peak <= usable_bytes and pac_peak <= usable_bytes
        if fits_memory and cutoff < inf and pl['peak_step_bytes'] >= (1 << 24) and rate is None:
            # peak_step_bytes is 16 * largest product volume. Probe that
            # footprint, capped by separately admitted scratch (32 B/entry
            # covers input, product, reduction, rescaling and range masks).
            largest_product = pl['peak_step_bytes'] // 16
            probe_cap = max(0, usable_bytes-base_bytes) // 32
            probe_entries = 4 * (min(max(1 << 20, largest_product), probe_cap) // 4)
            if probe_entries >= 2048:
                rate = measure_rate(deadline, entries=probe_entries)
                rate.update(largest_product_entries=largest_product,
                            admitted_probe_bytes=32 * probe_entries,
                            probe_covers_largest_product=probe_entries >= largest_product)
        entries, groups = dense_traffic(pl['program'])
        forecast = None if rate is None else rate['seconds_per_entry'] * entries + rate['seconds_per_group'] * groups
        fits_time = forecast is None or forecast <= max(0., cutoff - clock())
        tried.append(dict(cap=cap_try, construct_peak=construct_peak, pac_peak=pac_peak,
            splits=pl['splits'], fits=fits_memory and fits_time, fits_memory=fits_memory,
            fits_time=fits_time, forecast_s=forecast, dense_entry_traffic=entries,
            calibration=rate))
        if tried[-1]['fits']: return cap_try, pl, tried
    return None, None, tried

