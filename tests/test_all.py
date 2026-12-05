import subprocess
import sys
from helpers import RESULTS

MODULES = ["test_honeypot_1", "test_api", "test_mqtt", "test_postgres"]

for m in MODULES:
    print(f"\n=== {m} ===")
    subprocess.run([sys.executable, f"{m}.py"])

passed = sum(1 for _, ok, _ in RESULTS if ok)
print(f"\nSummary: {passed}/{len(RESULTS)} checks passed")