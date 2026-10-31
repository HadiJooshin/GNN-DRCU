Percent of nets in each group with the property (pooled over designs). DRC columns from Innovus verify_drc on the final solution (ISPD-18 only).

| contest   | group                  |    nets |   io |   macro |   any_pin_noM1 |   all_pins_noM1 |   any_offtrack | drc_final   | drc_pin   | drc_outofdie   |
|:----------|:-----------------------|--------:|-----:|--------:|---------------:|----------------:|---------------:|:------------|:----------|:---------------|
| ISPD18    | y_persist12=1          |   10410 |  3.3 |    30   |           33.3 |               0 |           38.4 | 36.5        | 1.1       | 0.4            |
| ISPD18    | y_any=1, y_persist12=0 |   28050 |  3.7 |     0   |            3.7 |               0 |           31.7 | 3.7         | 0.5       | 0.1            |
| ISPD18    | all nets               | 1048499 |  0.8 |     0.3 |            1.1 |               0 |           17.5 | 1.4         | 0.2       | 0.1            |
| ISPD19    | y_persist12=1          |  173116 |  2.9 |     1.3 |            4.3 |               0 |           29.1 | n/a         | n/a       | n/a            |
| ISPD19    | y_any=1, y_persist12=0 |  313332 |  1.9 |     0.5 |            2.4 |               0 |           32.3 | n/a         | n/a       | n/a            |
| ISPD19    | all nets               | 3130933 |  0.5 |     0.3 |            1.3 |               0 |           27.6 | n/a         | n/a       | n/a            |

ISPD-18 per design, among y_persist12=1 nets (%):

| design        |   pos |   io |   macro |   any_pin_noM1 |   all_pins_noM1 |   any_offtrack |   drc_final |   drc_pin |   drc_outofdie |
|:--------------|------:|-----:|--------:|---------------:|----------------:|---------------:|------------:|----------:|---------------:|
| ispd18_test1  |    13 |  0   |     0   |            0   |               0 |           53.8 |         0   |       0   |            0   |
| ispd18_test10 |  3722 |  1.3 |     0   |            1.3 |               0 |           65.3 |        61.2 |       0.6 |            0   |
| ispd18_test2  |   242 |  3.3 |     0   |            3.3 |               0 |           23.1 |         0   |       0   |            0   |
| ispd18_test3  |   659 | 14.6 |    39.6 |           54   |               0 |           20.9 |        44   |       7.9 |            3.9 |
| ispd18_test4  |  1398 |  5.3 |    18.7 |           23.9 |               0 |           11.2 |        15.7 |       0.9 |            0.4 |
| ispd18_test5  |   669 |  1.9 |    77.9 |           79.7 |               0 |           30.9 |        18.8 |       0   |            0.1 |
| ispd18_test6  |   307 |  3.6 |     0   |            3.6 |               0 |           62.5 |        21.8 |       3.3 |            0   |
| ispd18_test7  |  1457 |  2.5 |    71.4 |           73.9 |               0 |           18.9 |        24.4 |       0.5 |            0.1 |
| ispd18_test8  |  1517 |  2.4 |    68.6 |           71   |               0 |           20.6 |        24.7 |       0.5 |            0.1 |
| ispd18_test9  |   426 |  5.6 |     0   |            5.6 |               0 |           52.1 |        20.2 |       0   |            0.7 |
