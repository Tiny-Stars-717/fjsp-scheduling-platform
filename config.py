import os
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
BENCHMARK_DIR = os.path.join(DATA_DIR, "benchmarks")
DB_PATH = os.path.join(BASE_DIR, "fjsp.db")

RANDOM_SEED = 42
