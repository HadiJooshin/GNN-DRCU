Pairs with exact_share >= 0.05 (fraction of the smaller design's nets with identical name AND identical instance/pin list):

| a             | b             |   nets_a |   nets_b |   exact_share |   struct_overlap |
|:--------------|:--------------|---------:|---------:|--------------:|-----------------:|
| ispd18_test1  | ispd19_test1  |     3153 |     3153 |        1      |           0.4577 |
| ispd18_test4  | ispd19_test2  |    72410 |    72410 |        1      |           0.3338 |
| ispd18_test7  | ispd18_test8  |   179863 |   179863 |        1      |           1      |
| ispd18_test7  | ispd19_test6  |   179863 |   179863 |        1      |           0.3401 |
| ispd18_test7  | ispd19_test8  |   179863 |   537577 |        1      |           0.3401 |
| ispd18_test7  | ispd19_test7  |   179863 |   358720 |        1      |           0.3401 |
| ispd19_test8  | ispd19_test10 |   537577 |   895253 |        1      |           1      |
| ispd19_test9  | ispd19_test10 |   895252 |   895253 |        1      |           1      |
| ispd18_test7  | ispd19_test9  |   179863 |   895252 |        1      |           0.3401 |
| ispd18_test7  | ispd19_test10 |   179863 |   895253 |        1      |           0.3401 |
| ispd18_test8  | ispd19_test7  |   179863 |   358720 |        1      |           0.3401 |
| ispd18_test8  | ispd19_test6  |   179863 |   179863 |        1      |           0.3401 |
| ispd18_test8  | ispd19_test9  |   179863 |   895252 |        1      |           0.3401 |
| ispd18_test8  | ispd19_test8  |   179863 |   537577 |        1      |           0.3401 |
| ispd18_test8  | ispd19_test10 |   179863 |   895253 |        1      |           0.3401 |
| ispd19_test6  | ispd19_test10 |   179863 |   895253 |        1      |           1      |
| ispd19_test7  | ispd19_test8  |   358720 |   537577 |        1      |           1      |
| ispd19_test7  | ispd19_test9  |   358720 |   895252 |        1      |           1      |
| ispd19_test7  | ispd19_test10 |   358720 |   895253 |        1      |           1      |
| ispd19_test8  | ispd19_test9  |   537577 |   895252 |        1      |           1      |
| ispd19_test6  | ispd19_test8  |   179863 |   537577 |        1      |           1      |
| ispd19_test6  | ispd19_test7  |   179863 |   358720 |        1      |           1      |
| ispd19_test6  | ispd19_test9  |   179863 |   895252 |        1      |           1      |
| ispd18_test7  | ispd18_test9  |   179863 |   178858 |        0.9967 |           0.9967 |
| ispd18_test9  | ispd19_test10 |   178858 |   895253 |        0.9967 |           0.3368 |
| ispd18_test9  | ispd19_test7  |   178858 |   358720 |        0.9967 |           0.3368 |
| ispd18_test9  | ispd19_test6  |   178858 |   179863 |        0.9967 |           0.336  |
| ispd18_test9  | ispd19_test8  |   178858 |   537577 |        0.9967 |           0.3368 |
| ispd18_test8  | ispd18_test9  |   179863 |   178858 |        0.9967 |           0.9967 |
| ispd18_test9  | ispd19_test9  |   178858 |   895252 |        0.9967 |           0.3368 |
| ispd18_test9  | ispd18_test10 |   178858 |   182000 |        0.9952 |           0.9952 |
| ispd18_test7  | ispd18_test10 |   179863 |   182000 |        0.9864 |           0.9864 |
| ispd18_test8  | ispd18_test10 |   179863 |   182000 |        0.9864 |           0.9864 |
| ispd18_test10 | ispd19_test6  |   182000 |   179863 |        0.9864 |           0.3324 |
| ispd18_test10 | ispd19_test9  |   182000 |   895252 |        0.9748 |           0.3293 |
| ispd18_test10 | ispd19_test10 |   182000 |   895253 |        0.9748 |           0.3293 |
| ispd18_test10 | ispd19_test7  |   182000 |   358720 |        0.9748 |           0.3293 |
| ispd18_test10 | ispd19_test8  |   182000 |   537577 |        0.9748 |           0.3293 |

Background (pairs with exact_share < 0.05): struct_overlap median 0.025, max 0.990
