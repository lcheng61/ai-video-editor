"""Run the independent synthetic fixture suite."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
if __name__ == "__main__":
    unittest.main(module=None,argv=["validator","discover","-s","tests","-p","validator_checks.py"])
