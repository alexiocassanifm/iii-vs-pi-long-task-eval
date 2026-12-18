| harness | rep | status | passed | solved | public_ok | failed | wall_s | turns | compactions | native_compactions | prompt_tok | output_tok | total_tok | prefill_tok | max_prompt_tok | other_gen | cut_gen | length_stops | http_errors | infra_error |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pi | 1 | exit 0 | True | 8 | True | - | 1290.8 | 28 | 0 | 2 | 507654 | 32110 | 539764 | 52540 | 34962 | 2 | 0 | 0 | 0 | False |
| iii | 1 | completed | True | 8 | True | - | 1038.1 | 42 | 0 | 0 | 939652 | 26600 | 966252 | 26901 | 29902 | 0 | 0 | 1 | 0 | False |
| iii | 2 | completed | False | 7 | True | i5 | 1237.9 | 55 | 1 | 1 | 1398924 | 25395 | 1424319 | 76590 | 32832 | 1 | 0 | 0 | 0 | False |
| pi | 2 | exit 0 | False | 7 | True | i2 | 815.6 | 32 | 0 | 0 | 580361 | 23451 | 603812 | 10967 | 32745 | 0 | 0 | 0 | 0 | False |
| pi | 3 | exit 0 | True | 8 | True | - | 2008.6 | 31 | 0 | 3 | 721007 | 41486 | 762493 | 128544 | 42298 | 3 | 0 | 0 | 0 | False |
| iii | 3 | completed | False | 7 | True | i7 | 2271.1 | 64 | 2 | 2 | 1704888 | 40750 | 1745638 | 119815 | 35743 | 3 | 1 | 0 | 0 | False |

Median (min to max) over valid runs:

| | pi | iii |
|---|---|---|
| pass 8/8 | 2/3 | 1/3 |
| solved | 8 (7 to 8) | 7 (7 to 8) |
| wall_s | 1,291 (816 to 2,009) | 1,238 (1,038 to 2,271) |
| turns | 31 (28 to 32) | 55 (42 to 64) |
| native_compactions | 2 (0 to 3) | 1 (0 to 2) |
| total_tok | 603,812 (539,764 to 762,493) | 1,424,319 (966,252 to 1,745,638) |
| prompt_tok | 580,361 (507,654 to 721,007) | 1,398,924 (939,652 to 1,704,888) |
| output_tok | 32,110 (23,451 to 41,486) | 26,600 (25,395 to 40,750) |
| prefill_tok | 52,540 (10,967 to 128,544) | 76,590 (26,901 to 119,815) |
