"""Evaluation of the M5 simulation: run the agent on the case set, measure it, and score it.

This package runs the agent (through the case store's service and in-process); the case
generator ``governance_sim`` never imports it, so the generator stays provably independent
of the agent (tests/test_sim_independence.py, tests/test_eval_run.py).
"""
