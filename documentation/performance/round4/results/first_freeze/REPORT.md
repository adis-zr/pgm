# Untuned runtime performance — exposed external regression

Validity: **FAIL**. Completeness: **PASS**. 732/732 cells; 3328.403 supervised seconds.

| Arm | Both-repeat completions | One-repeat only |
|---|---:|---:|
| BASE_ACCEPTED | 45 | 0 |
| PGM_ACCEPTED | 45 | 0 |
| BASE_AUTOMATIC | 54 | 0 |
| PGM_AUTOMATIC | 53 | 0 |
| LIBDAI_JT | 34 | 0 |
| LIBDAI_BP | 61 | 0 |

Same-host preservation:

- accepted: **PASS**, baseline 45, candidate 45; losses []; gains [].
- automatic: **FAIL**, baseline 54, candidate 53; losses ['MUNIN1']; gains [].

| Comparison | Mutual tasks | Median candidate/comparator wall | Faster in both repeats | Slower in both repeats | Confirmed cost flags |
|---|---:|---:|---:|---:|---:|
| accepted_preservation | 45 | 1.001 | 9 | 10 | 0 |
| automatic_vs_automatic | 53 | 1.007 | 16 | 24 | 9 |
| automatic_vs_accepted | 45 | 1.015 | 21 | 20 | 9 |
| accepted_vs_jt | 27 | 12.182 | 4 | 22 | 20 |
| automatic_vs_jt | 34 | 1.941 | 13 | 21 | 18 |
| accepted_vs_bp_points | 45 | 57.886 | 1 | 44 | 44 |
| automatic_vs_bp_points | 53 | 24.852 | 3 | 50 | 50 |

Historical round-2 completion targets (separate campaign):

- accepted: retained 40/40; candidate losses []; same-host baseline historical losses [].
- automatic: retained 51/52; candidate losses ['MUNIN1']; same-host baseline historical losses [].

Release gates:

| Gate | Decision |
|---|---|
| strict_validity | FAIL |
| full_matrix | PASS |
| accepted_preservation | PASS |
| automatic_union_preservation | FAIL |
| partial_coordinate_preservation | PASS |
| bn13_anytime_return | PASS |
| accepted_preservation_cost | PASS |
| automatic_vs_automatic_cost | FAIL |

Release: **HOLD**. Previous automatic target: 51/52 retained; losses ['MUNIN1'].

Censored resource-killed comparator outputs: 2. Typed late empty deadline refusals: 0. Both are nonanswers; neither contributes a completion or latency ratio.

Partial-coordinate diagnostics:

- accepted_preservation: 1752 gained and 0 lost coordinate instances across 32 cells with at least one incomplete arm. Separate from completion preservation.
- automatic_vs_automatic: 62 gained and 312 lost coordinate instances across 16 cells with at least one incomplete arm. Separate from completion preservation.
- automatic_vs_accepted: 7698 gained and 0 lost coordinate instances across 32 cells with at least one incomplete arm. Separate from completion preservation.

Material end-to-end gains (descriptive; no mandatory win):

- accepted_preservation: 0; by family {}; tasks [].
- automatic_vs_automatic: 6; by family {'Pedigree': 1, 'bnlearn': 4, 'unknown': 1}; tasks [{'task': 'ANDES', 'family': 'bnlearn', 'ratios_per_repeat': [0.21460521544685837, 0.218396901824276], 'saved_seconds': [0.9830977110004824, 0.9966606059997503]}, {'task': 'Alchemy_11', 'family': 'unknown', 'ratios_per_repeat': [0.6221481457828263, 0.6819093567994646], 'saved_seconds': [0.6100122879997798, 0.502597433000119]}, {'task': 'BARLEY', 'family': 'bnlearn', 'ratios_per_repeat': [0.21353514650712926, 0.20562777945196756], 'saved_seconds': [8.968541299999742, 8.885112828999809]}, {'task': 'DIABETES', 'family': 'bnlearn', 'ratios_per_repeat': [0.31544541074666643, 0.3176364925398541], 'saved_seconds': [7.8647328329998345, 7.764574789999642]}, {'task': 'MILDEW', 'family': 'bnlearn', 'ratios_per_repeat': [0.38705181043487, 0.39519583091769067], 'saved_seconds': [4.914854759000264, 4.81931709499986]}, {'task': 'Pedigree_13', 'family': 'Pedigree', 'ratios_per_repeat': [0.022112771339720873, 0.021343133880675196], 'saved_seconds': [14.70510090100015, 14.659637056000065]}].

BN_13 anytime return: **PASS**.

- PGM_ACCEPTED repeat 1: 232 valid coordinates; complete=True; outcome=COMPLETE.
- PGM_ACCEPTED repeat 2: 232 valid coordinates; complete=True; outcome=COMPLETE.
- PGM_AUTOMATIC repeat 1: 232 valid coordinates; complete=True; outcome=COMPLETE.
- PGM_AUTOMATIC repeat 2: 232 valid coordinates; complete=True; outcome=COMPLETE.

Source-bound JT comparison (candidate/JT; <=10 median in each repeat means typical same-order cost):

- PGM_AUTOMATIC: **SUPPORTED**; exact-algorithm cohort 33/34; per-repeat {'1': {'count': 33, 'median_ratio': 1.9010131126907417, 'geometric_mean_ratio': 2.4749546406170695, 'p90_ratio': 16.94198551460911, 'maximum_ratio': 50.43883910685549, 'median_excess_seconds': 0.14213419200041244, 'maximum_excess_seconds': 9.470273486000224, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}, '2': {'count': 33, 'median_ratio': 2.31978014441297, 'geometric_mean_ratio': 2.573683187403475, 'p90_ratio': 18.480237275362732, 'maximum_ratio': 51.797037476069534, 'median_excess_seconds': 0.1371301469998798, 'maximum_excess_seconds': 8.934305168999344, 'over_10': ['ALARM', 'ANDES', 'ASIA', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}}; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
  - EXACT_ALGORITHM_ENCLOSURE: 32 tasks; per-repeat {'1': {'count': 32, 'median_ratio': 2.131843515822193, 'geometric_mean_ratio': 2.639589701101126, 'p90_ratio': 16.94198551460911, 'maximum_ratio': 50.43883910685549, 'median_excess_seconds': 0.1479667520000021, 'maximum_excess_seconds': 9.470273486000224, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}, '2': {'count': 32, 'median_ratio': 2.685795512448782, 'geometric_mean_ratio': 2.731680028725675, 'p90_ratio': 18.480237275362732, 'maximum_ratio': 51.797037476069534, 'median_excess_seconds': 0.1677312695001092, 'maximum_excess_seconds': 8.934305168999344, 'over_10': ['ALARM', 'ANDES', 'ASIA', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}}.
  - PAC: 1 tasks; per-repeat {'1': {'count': 1, 'median_ratio': 0.7263066551644064, 'geometric_mean_ratio': 0.7263066551644064, 'p90_ratio': 0.7263066551644064, 'maximum_ratio': 0.7263066551644064, 'median_excess_seconds': -4.04014541100014, 'maximum_excess_seconds': -4.04014541100014, 'over_10': [], 'over_100': []}, '2': {'count': 1, 'median_ratio': 0.7062981282471272, 'geometric_mean_ratio': 0.7062981282471272, 'p90_ratio': 0.7062981282471272, 'maximum_ratio': 0.7062981282471272, 'median_excess_seconds': -4.26039131699963, 'maximum_excess_seconds': -4.26039131699963, 'over_10': [], 'over_100': []}}.
  - STRICT_EXACT: 1 tasks; per-repeat {'1': {'count': 1, 'median_ratio': 0.31517621899287296, 'geometric_mean_ratio': 0.31517621899287296, 'p90_ratio': 0.31517621899287296, 'maximum_ratio': 0.31517621899287296, 'median_excess_seconds': -5.503411509999751, 'maximum_excess_seconds': -5.503411509999751, 'over_10': [], 'over_100': []}, '2': {'count': 1, 'median_ratio': 0.3824400274434297, 'geometric_mean_ratio': 0.3824400274434297, 'p90_ratio': 0.3824400274434297, 'maximum_ratio': 0.3824400274434297, 'median_excess_seconds': -4.143824508999387, 'maximum_excess_seconds': -4.143824508999387, 'over_10': [], 'over_100': []}}.
- PGM_ACCEPTED: **NOT_SUPPORTED**; exact-algorithm cohort 26/27; per-repeat {'1': {'count': 26, 'median_ratio': 11.990258050001387, 'geometric_mean_ratio': 6.449418085556623, 'p90_ratio': 50.78554037270931, 'maximum_ratio': 75.37904990173566, 'median_excess_seconds': 0.7630150794998372, 'maximum_excess_seconds': 10.985573877000206, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'DIABETES', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}, '2': {'count': 26, 'median_ratio': 12.893211867720765, 'geometric_mean_ratio': 6.149987986806038, 'p90_ratio': 41.1982549293215, 'maximum_ratio': 92.43815981115586, 'median_excess_seconds': 0.5505205475001276, 'maximum_excess_seconds': 10.666622882999945, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'DIABETES', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}}; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
  - EXACT_ALGORITHM_ENCLOSURE: 19 tasks; per-repeat {'1': {'count': 19, 'median_ratio': 8.617287008468216, 'geometric_mean_ratio': 5.909135209760506, 'p90_ratio': 56.21902096876462, 'maximum_ratio': 75.37904990173566, 'median_excess_seconds': 3.334259292000297, 'maximum_excess_seconds': 10.985573877000206, 'over_10': ['DIABETES', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}, '2': {'count': 19, 'median_ratio': 7.591572806339823, 'geometric_mean_ratio': 5.84970557332214, 'p90_ratio': 81.42621855913093, 'maximum_ratio': 92.43815981115586, 'median_excess_seconds': 3.5647360349994415, 'maximum_excess_seconds': 10.666622882999945, 'over_10': ['DIABETES', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}}.
  - PAC: 1 tasks; per-repeat {'1': {'count': 1, 'median_ratio': 0.5019660515815663, 'geometric_mean_ratio': 0.5019660515815663, 'p90_ratio': 0.5019660515815663, 'maximum_ratio': 0.5019660515815663, 'median_excess_seconds': -7.351766527000109, 'maximum_excess_seconds': -7.351766527000109, 'over_10': [], 'over_100': []}, '2': {'count': 1, 'median_ratio': 0.5146740708968545, 'geometric_mean_ratio': 0.5146740708968545, 'p90_ratio': 0.5146740708968545, 'maximum_ratio': 0.5146740708968545, 'median_excess_seconds': -7.040058552999653, 'maximum_excess_seconds': -7.040058552999653, 'over_10': [], 'over_100': []}}.
  - STRICT_EXACT: 7 tasks; per-repeat {'1': {'count': 7, 'median_ratio': 18.113178524084425, 'geometric_mean_ratio': 8.178133012682132, 'p90_ratio': 50.78554037270931, 'maximum_ratio': 50.78554037270931, 'median_excess_seconds': 0.19283816700044554, 'maximum_excess_seconds': 0.2872125080002661, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'HAILFINDER', 'INSURANCE'], 'over_100': []}, '2': {'count': 7, 'median_ratio': 13.021639491572893, 'geometric_mean_ratio': 7.04504130425934, 'p90_ratio': 23.937784944175746, 'maximum_ratio': 23.937784944175746, 'median_excess_seconds': 0.20727302999966923, 'maximum_excess_seconds': 0.2895002840004963, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'HAILFINDER', 'INSURANCE'], 'over_100': []}}.
- BASE_AUTOMATIC: **SUPPORTED**; exact-algorithm cohort 33/34; per-repeat {'1': {'count': 33, 'median_ratio': 2.961025977575613, 'geometric_mean_ratio': 2.7807997183811115, 'p90_ratio': 36.361911715931434, 'maximum_ratio': 57.98227006892875, 'median_excess_seconds': 0.16893316200003028, 'maximum_excess_seconds': 14.778275785000005, 'over_10': ['ALARM', 'ANDES', 'ASIA', 'BARLEY', 'DIABETES', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Pedigree_13', 'Promedus_33', 'Promedus_36', 'WIN95PTS'], 'over_100': []}, '2': {'count': 33, 'median_ratio': 3.1744681557126455, 'geometric_mean_ratio': 2.8300013455636654, 'p90_ratio': 28.453153169926047, 'maximum_ratio': 142.98794626630755, 'median_excess_seconds': 0.14416736200018931, 'maximum_excess_seconds': 14.87458370100012, 'over_10': ['ALARM', 'ANDES', 'CHILD', 'DIABETES', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Pedigree_13', 'Promedus_33', 'Promedus_36', 'WIN95PTS'], 'over_100': ['Pedigree_13']}}; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
  - EXACT_ALGORITHM_ENCLOSURE: 26 tasks; per-repeat {'1': {'count': 26, 'median_ratio': 1.764342680934483, 'geometric_mean_ratio': 2.2417081350541483, 'p90_ratio': 37.64624254463918, 'maximum_ratio': 57.98227006892875, 'median_excess_seconds': 0.2299138440000661, 'maximum_excess_seconds': 14.778275785000005, 'over_10': ['ALARM', 'BARLEY', 'DIABETES', 'INSURANCE', 'MILDEW', 'Pedigree_13', 'Promedus_33', 'Promedus_36'], 'over_100': []}, '2': {'count': 26, 'median_ratio': 2.0521677931519875, 'geometric_mean_ratio': 2.2255299182399777, 'p90_ratio': 28.453153169926047, 'maximum_ratio': 142.98794626630755, 'median_excess_seconds': 0.19176152499994714, 'maximum_excess_seconds': 14.87458370100012, 'over_10': ['ALARM', 'DIABETES', 'INSURANCE', 'MILDEW', 'Pedigree_13', 'Promedus_33', 'Promedus_36'], 'over_100': ['Pedigree_13']}}.
  - PAC: 1 tasks; per-repeat {'1': {'count': 1, 'median_ratio': 0.8254455207669434, 'geometric_mean_ratio': 0.8254455207669434, 'p90_ratio': 0.8254455207669434, 'maximum_ratio': 0.8254455207669434, 'median_excess_seconds': -2.5766994030000205, 'maximum_excess_seconds': -2.5766994030000205, 'over_10': [], 'over_100': []}, '2': {'count': 1, 'median_ratio': 0.8417357528637269, 'geometric_mean_ratio': 0.8417357528637269, 'p90_ratio': 0.8417357528637269, 'maximum_ratio': 0.8417357528637269, 'median_excess_seconds': -2.295755284999359, 'maximum_excess_seconds': -2.295755284999359, 'over_10': [], 'over_100': []}}.
  - STRICT_EXACT: 7 tasks; per-repeat {'1': {'count': 7, 'median_ratio': 10.390005324879176, 'geometric_mean_ratio': 6.191446133060644, 'p90_ratio': 36.361911715931434, 'maximum_ratio': 36.361911715931434, 'median_excess_seconds': 0.13277756599973145, 'maximum_excess_seconds': 1.2173002170002292, 'over_10': ['ANDES', 'ASIA', 'HAILFINDER', 'WIN95PTS'], 'over_100': []}, '2': {'count': 7, 'median_ratio': 10.574181535676995, 'geometric_mean_ratio': 6.908507935413132, 'p90_ratio': 55.230311248477086, 'maximum_ratio': 55.230311248477086, 'median_excess_seconds': 0.14416736200018931, 'maximum_excess_seconds': 1.252061400000457, 'over_10': ['ANDES', 'CHILD', 'HAILFINDER', 'WIN95PTS'], 'over_100': []}}.
- BASE_ACCEPTED: **NOT_SUPPORTED**; exact-algorithm cohort 26/27; per-repeat {'1': {'count': 26, 'median_ratio': 12.264609750691907, 'geometric_mean_ratio': 6.410351885803761, 'p90_ratio': 45.530114164052904, 'maximum_ratio': 68.461538305143, 'median_excess_seconds': 0.7160592260001977, 'maximum_excess_seconds': 10.701520988000084, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'DIABETES', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}, '2': {'count': 26, 'median_ratio': 12.111557375143516, 'geometric_mean_ratio': 6.153561206802644, 'p90_ratio': 39.83575021126146, 'maximum_ratio': 95.49825197549804, 'median_excess_seconds': 0.547807593500238, 'maximum_excess_seconds': 10.895252020000044, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'DIABETES', 'HAILFINDER', 'INSURANCE', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}}; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
  - EXACT_ALGORITHM_ENCLOSURE: 19 tasks; per-repeat {'1': {'count': 19, 'median_ratio': 8.415865631185271, 'geometric_mean_ratio': 5.906959919538197, 'p90_ratio': 57.74174477688307, 'maximum_ratio': 68.461538305143, 'median_excess_seconds': 3.365850985000179, 'maximum_excess_seconds': 10.701520988000084, 'over_10': ['DIABETES', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}, '2': {'count': 19, 'median_ratio': 7.822226782071477, 'geometric_mean_ratio': 5.855296684844053, 'p90_ratio': 90.36572990985673, 'maximum_ratio': 95.49825197549804, 'median_excess_seconds': 3.568925378000131, 'maximum_excess_seconds': 10.895252020000044, 'over_10': ['DIABETES', 'MILDEW', 'Promedus_33', 'Promedus_36', 'Segmentation_11', 'Segmentation_12', 'Segmentation_13', 'Segmentation_16', 'WIN95PTS'], 'over_100': []}}.
  - PAC: 1 tasks; per-repeat {'1': {'count': 1, 'median_ratio': 0.5143360537017826, 'geometric_mean_ratio': 0.5143360537017826, 'p90_ratio': 0.5143360537017826, 'maximum_ratio': 0.5143360537017826, 'median_excess_seconds': -7.169165787000111, 'maximum_excess_seconds': -7.169165787000111, 'over_10': [], 'over_100': []}, '2': {'count': 1, 'median_ratio': 0.5051106116320958, 'geometric_mean_ratio': 0.5051106116320958, 'p90_ratio': 0.5051106116320958, 'maximum_ratio': 0.5051106116320958, 'median_excess_seconds': -7.1787845290000405, 'maximum_excess_seconds': -7.1787845290000405, 'over_10': [], 'over_100': []}}.
  - STRICT_EXACT: 7 tasks; per-repeat {'1': {'count': 7, 'median_ratio': 12.755298770206954, 'geometric_mean_ratio': 8.003638268436978, 'p90_ratio': 45.530114164052904, 'maximum_ratio': 45.530114164052904, 'median_excess_seconds': 0.17248191999988194, 'maximum_excess_seconds': 0.31994556700010435, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'HAILFINDER', 'INSURANCE'], 'over_100': []}, '2': {'count': 7, 'median_ratio': 13.836703599579714, 'geometric_mean_ratio': 7.041972883105718, 'p90_ratio': 22.90822716116942, 'maximum_ratio': 22.90822716116942, 'median_excess_seconds': 0.16432978300053946, 'maximum_excess_seconds': 0.28736141599983966, 'over_10': ['ALARM', 'ASIA', 'CHILD', 'HAILFINDER', 'INSURANCE'], 'over_100': []}}.
- Confirmed original-coordinate losses, accepted_preservation: []; all per-replicate losses: [].
- Confirmed original-coordinate losses, automatic_vs_automatic: []; all per-replicate losses: [{'task': 'MUNIN1', 'replicate': 1, 'coordinates': ['100:0', '100:1', '107:0', '109:0', '109:1', '116:0', '116:1', '118:0', '11:0', '11:1', '120:0', '120:1', '123:0', '123:1', '123:2', '124:0', '124:1', '126:0', '126:1', '126:2', '127:0', '127:1', '129:0', '129:1', '130:0', '130:1', '131:0', '131:1', '132:0', '133:0', '133:1', '134:0', '134:1', '136:0', '136:1', '137:0', '138:0', '138:1', '140:0', '141:0', '147:0', '149:0', '149:1', '150:0', '150:1', '151:0', '152:0', '152:1', '154:2', '154:3', '156:2', '157:2', '159:2', '160:2', '160:3', '161:1', '162:0', '162:1', '162:2', '162:3', '163:0', '163:1', '164:0', '164:1', '164:2', '164:3', '165:2', '165:3', '166:0', '166:1', '168:0', '169:0', '16:1', '16:2', '171:5', '173:0', '177:0', '177:1', '179:5', '17:1', '17:2', '17:3', '181:0', '181:1', '184:3', '18:0', '18:1', '18:2', '19:1', '19:2', '22:0', '22:2', '23:0', '23:1', '26:0', '27:0', '27:1', '37:0', '42:0', '42:1', '43:0', '43:1', '48:0', '48:1', '49:0', '49:1', '50:0', '53:0', '53:1', '57:0', '59:0', '59:1', '61:2', '62:2', '63:0', '63:1', '63:2', '64:0', '64:1', '6:0', '6:1', '6:2', '70:2', '70:3', '71:0', '71:1', '73:0', '73:1', '76:0', '78:0', '78:1', '79:0', '79:1', '79:2', '80:0', '80:1', '80:2', '84:0', '85:2', '85:3', '87:0', '87:1', '87:2', '87:3', '8:0', '8:1', '91:0', '91:1', '91:2', '95:0', '95:1', '97:0', '98:0', '98:1', '9:0', '9:1'], 'mutual_incomplete': False}, {'task': 'MUNIN1', 'replicate': 2, 'coordinates': ['100:0', '100:1', '107:0', '109:0', '109:1', '116:0', '116:1', '118:0', '11:0', '11:1', '120:0', '120:1', '123:0', '123:1', '123:2', '124:0', '124:1', '126:0', '126:1', '126:2', '127:0', '127:1', '129:0', '129:1', '130:0', '130:1', '131:0', '131:1', '132:0', '133:0', '133:1', '134:0', '134:1', '136:0', '136:1', '137:0', '138:0', '138:1', '140:0', '141:0', '147:0', '149:0', '149:1', '150:0', '150:1', '151:0', '152:0', '152:1', '154:2', '154:3', '156:2', '157:2', '159:2', '160:2', '160:3', '161:1', '162:0', '162:1', '162:2', '162:3', '163:0', '163:1', '164:0', '164:1', '164:2', '164:3', '165:2', '165:3', '166:0', '166:1', '168:0', '169:0', '16:1', '16:2', '171:5', '173:0', '177:0', '177:1', '179:5', '17:1', '17:2', '17:3', '181:0', '181:1', '184:3', '18:0', '18:1', '18:2', '19:1', '19:2', '22:0', '22:2', '23:0', '23:1', '26:0', '27:0', '27:1', '37:0', '42:0', '42:1', '43:0', '43:1', '48:0', '48:1', '49:0', '49:1', '50:0', '53:0', '53:1', '57:0', '59:0', '59:1', '61:2', '62:2', '63:0', '63:1', '63:2', '64:0', '64:1', '6:0', '6:1', '6:2', '70:2', '70:3', '71:0', '71:1', '73:0', '73:1', '76:0', '78:0', '78:1', '79:0', '79:1', '79:2', '80:0', '80:1', '80:2', '84:0', '85:2', '85:3', '87:0', '87:1', '87:2', '87:3', '8:0', '8:1', '91:0', '91:1', '91:2', '95:0', '95:1', '97:0', '98:0', '98:1', '9:0', '9:1'], 'mutual_incomplete': False}].

Published coordinate instances: 467958; JT comparisons: 179272; exclusions after allowance: 0; deterministic conflicts: 0.

Limitations:

- All 61 tasks are exposed regression inputs; none is an unseen evaluation.
- JT agreement is numerical agreement with a 5e-10 serialization allowance, not an independent proof of every large marginal.
- BP output and convergence do not certify epsilon accuracy.
- Timeouts and missing outputs are censored; no speed ratio uses a failed task.
- Size-group comparisons are descriptive on mutual completions, not a scaling theorem.
- Phase timings are diagnostic and not necessarily disjoint; end-to-end supervised wall is authoritative.
- Checkpoint hashes authenticate the final decoded coordinate commitment, not durable delivery of an earlier checkpoint; controlled cutoff tests establish the retention behavior.

Validation issues:

- Candidate publication provenance fault: Promedus_12__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_12__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_12__PGM_AUTOMATIC__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_12__PGM_AUTOMATIC__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_18__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_18__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_18__PGM_AUTOMATIC__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_18__PGM_AUTOMATIC__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_33__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_33__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_36__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_36__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_37__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_37__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_37__PGM_AUTOMATIC__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: Promedus_37__PGM_AUTOMATIC__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: WIN95PTS__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: WIN95PTS__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: linkage_13__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: linkage_13__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: linkage_13__PGM_AUTOMATIC__r1: attempt 1: malformed retained coordinate list
- Candidate publication provenance fault: linkage_13__PGM_AUTOMATIC__r2: attempt 1: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_186.fg__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_186.fg__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_186.fg__PGM_AUTOMATIC__r1: attempt 1: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_186.fg__PGM_AUTOMATIC__r2: attempt 1: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_188.fg__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_188.fg__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_188.fg__PGM_AUTOMATIC__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_188.fg__PGM_AUTOMATIC__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_209.fg__PGM_ACCEPTED__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_209.fg__PGM_ACCEPTED__r2: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_209.fg__PGM_AUTOMATIC__r1: attempt 0: malformed retained coordinate list
- Candidate publication provenance fault: or_chain_209.fg__PGM_AUTOMATIC__r2: attempt 0: malformed retained coordinate list
