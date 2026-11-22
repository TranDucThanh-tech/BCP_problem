# BCP Phase 2 Experimental Evaluation & Benchmark Report

**Date:** 2026-11-22 14:43:22
**Environment:** Linux (x86_64), Python 3.14.4, PySAT / CaDiCaL 1.5.3

## Summary of Experiments
This evaluation verifies the 8 required Phase 2 experimental questions:
1. Existing baseline vs Preprocessing enabled.
2. Variable reduction disabled vs enabled.
3. Edge-based LB vs Clique-based LB.
4. Different Greedy orderings.
5. Greedy vs BCP-specific Greedy (DSATUR).
6. Greedy vs Greedy + Local Search.
7. Search Strategies (Binary vs Bottom-Up vs Galloping).
8. Full Phase 2 vs Baseline (cnf:plain).

### Exp 1: Preprocessing

| experiment | instance | span_no_prep | wall_no_prep | span_with_prep | wall_with_prep | prep_time | components | isolated |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Exp1_Preprocessing | c21_1_d1.col | 7 | 0.0101 | 7 | 0.0076 | 0.0003 | 1 | 0 |
| Exp1_Preprocessing | c21_2_d1.col | 9 | 0.0257 | 9 | 0.0233 | 0.0003 | 1 | 0 |
| Exp1_Preprocessing | c21_3_d1.col | 7 | 0.0112 | 7 | 0.0077 | 0.0004 | 1 | 0 |
| Exp1_Preprocessing | GEOM20.col | 21 | 0.0376 | 21 | 0.0139 | 0.0002 | 6 | 2 |
| Exp1_Preprocessing | GEOM20a.col | 20 | 0.039 | 20 | 0.0331 | 0.0002 | 3 | 1 |
| Exp1_Preprocessing | GEOM30.col | 28 | 0.1361 | 28 | 0.065 | 0.0002 | 4 | 0 |

### Exp 2: Variable Reduction

| experiment | instance | span_no_red | wall_no_red | span_with_red | wall_with_red |
| --- | --- | --- | --- | --- | --- |
| Exp2_VariableReduction | c21_1_d1.col | 7 | 0.0093 | 7 | 0.0085 |
| Exp2_VariableReduction | c21_2_d1.col | 9 | 0.0218 | 9 | 0.0239 |
| Exp2_VariableReduction | c21_3_d1.col | 7 | 0.0074 | 7 | 0.0105 |
| Exp2_VariableReduction | GEOM20.col | 21 | 0.0133 | 21 | 0.0136 |
| Exp2_VariableReduction | GEOM20a.col | 20 | 0.0307 | 20 | 0.0307 |
| Exp2_VariableReduction | GEOM30.col | 28 | 0.0638 | 28 | 0.0589 |

### Exp 3: Lower Bounds

| experiment | instance | edge_lb | clique_size | clique_lb | combined_lb | clique_time | clique_is_valid |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Exp3_LowerBounds | c21_1_d1.col | 2 | 7 | 7 | 7 | 0.00104 | True |
| Exp3_LowerBounds | c21_2_d1.col | 3 | 7 | 7 | 7 | 0.00109 | True |
| Exp3_LowerBounds | c21_3_d1.col | 2 | 7 | 7 | 7 | 0.00098 | True |
| Exp3_LowerBounds | GEOM20.col | 10 | 5 | 5 | 10 | 0.00016 | True |
| Exp3_LowerBounds | GEOM20a.col | 10 | 5 | 5 | 10 | 0.00026 | True |
| Exp3_LowerBounds | GEOM30.col | 10 | 6 | 6 | 10 | 0.0003 | True |

### Exp 4 & 5: Greedy Orderings

| experiment | instance | degree_desc_span | degree_desc_time | degree_desc_valid | max_incident_weight_desc_span | max_incident_weight_desc_time | max_incident_weight_desc_valid | weighted_degree_desc_span | weighted_degree_desc_time | weighted_degree_desc_valid | bcp_domain_size_span | bcp_domain_size_time | bcp_domain_size_valid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Exp4_5_GreedyOrderings | c21_1_d1.col | 8 | 0.00011 | True | 8 | 0.00011 | True | 8 | 0.00011 | True | 8 | 0.00023 | True |
| Exp4_5_GreedyOrderings | c21_2_d1.col | 13 | 9e-05 | True | 13 | 9e-05 | True | 11 | 9e-05 | True | 12 | 0.00021 | True |
| Exp4_5_GreedyOrderings | c21_3_d1.col | 8 | 9e-05 | True | 8 | 9e-05 | True | 8 | 0.0001 | True | 8 | 0.00022 | True |
| Exp4_5_GreedyOrderings | GEOM20.col | 25 | 3e-05 | True | 25 | 3e-05 | True | 23 | 3e-05 | True | 25 | 0.00029 | True |
| Exp4_5_GreedyOrderings | GEOM20a.col | 29 | 5e-05 | True | 30 | 5e-05 | True | 27 | 7e-05 | True | 27 | 0.00023 | True |
| Exp4_5_GreedyOrderings | GEOM30.col | 34 | 6e-05 | True | 34 | 0.00011 | True | 36 | 6e-05 | True | 34 | 0.00025 | True |

### Exp 6: Local Search

| experiment | instance | greedy_span | greedy_time | ls_span | ls_time | ls_iterations | improvement | ls_valid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Exp6_LocalSearch | c21_1_d1.col | 8 | 0.0001 | 8 | 0.00023 | 2 | 0 | True |
| Exp6_LocalSearch | c21_2_d1.col | 13 | 9e-05 | 11 | 0.00039 | 6 | 2 | True |
| Exp6_LocalSearch | c21_3_d1.col | 8 | 9e-05 | 8 | 0.0002 | 2 | 0 | True |
| Exp6_LocalSearch | GEOM20.col | 25 | 3e-05 | 25 | 0.00015 | 1 | 0 | True |
| Exp6_LocalSearch | GEOM20a.col | 29 | 4e-05 | 27 | 0.00021 | 2 | 2 | True |
| Exp6_LocalSearch | GEOM30.col | 34 | 6e-05 | 34 | 0.00027 | 1 | 0 | True |

### Exp 7: Search Strategies

| experiment | instance | binary_span | binary_wall | binary_checks | bottom_up_span | bottom_up_wall | bottom_up_checks | galloping_span | galloping_wall | galloping_checks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Exp7_SearchStrategies | c21_1_d1.col | 7 | 0.008 | 1 | 7 | 0.0072 | 1 | 7 | 0.0076 | 1 |
| Exp7_SearchStrategies | c21_2_d1.col | 9 | 0.0228 | 3 | 9 | 0.0247 | 3 | 9 | 0.0222 | 3 |
| Exp7_SearchStrategies | c21_3_d1.col | 7 | 0.0074 | 1 | 7 | 0.0078 | 1 | 7 | 0.0072 | 1 |
| Exp7_SearchStrategies | GEOM20.col | 21 | 0.014 | 5 | 21 | 0.0273 | 13 | 21 | 0.0219 | 13 |
| Exp7_SearchStrategies | GEOM20a.col | 20 | 0.0315 | 11 | 20 | 0.057 | 26 | 20 | 0.0449 | 20 |
| Exp7_SearchStrategies | GEOM30.col | 28 | 0.0639 | 12 | 28 | 0.126 | 35 | 34 | 0.0838 | 22 |

### Exp 8: Baseline vs Phase 2

| experiment | instance | baseline_span | baseline_wall | phase2_span | phase2_wall | speedup | phase2_vars | phase2_clauses | phase2_checks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Exp8_BaselineVsPhase2 | c21_1_d1.col | 7 | 0.0233 | 7 | 0.0078 | 2.98 | 279 | 1373 | 1 |
| Exp8_BaselineVsPhase2 | c21_2_d1.col | 9 | 0.0221 | 9 | 0.0228 | 0.97 | 322 | 1581 | 3 |
| Exp8_BaselineVsPhase2 | c21_3_d1.col | 7 | 0.0212 | 7 | 0.0113 | 1.88 | 279 | 1373 | 1 |
| Exp8_BaselineVsPhase2 | GEOM20.col | 21 | 0.0272 | 21 | 0.0135 | 2.01 | 225 | 737 | 5 |
| Exp8_BaselineVsPhase2 | GEOM20a.col | 20 | 0.0367 | 20 | 0.0306 | 1.2 | 351 | 1276 | 11 |
| Exp8_BaselineVsPhase2 | GEOM30.col | 28 | 0.0271 | 28 | 0.0656 | 0.41 | 542 | 1759 | 12 |
