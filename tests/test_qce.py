import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from qce.engine import QCEError,doctor,run
class QceTests(unittest.TestCase):
 def test_doctor_fails_closed_without_wsl(self):
  with patch("qce.engine._wsl_path",return_value=None):
   d=doctor(); self.assertFalse(d.ready); self.assertFalse(d.wsl)
 def test_run_refuses_when_backend_unready(self):
  with tempfile.TemporaryDirectory() as d,patch("qce.engine.doctor") as doc:
   doc.return_value.ready=False; doc.return_value.reason="backend unavailable"
   with self.assertRaisesRegex(QCEError,"backend unavailable"): run(["python3","-V"],Path(d))
 def test_resource_bounds_are_validated(self):
  with tempfile.TemporaryDirectory() as d,patch("qce.engine.doctor") as doc:
   doc.return_value.ready=True; doc.return_value.selected_distribution="Ubuntu"
   with self.assertRaisesRegex(QCEError,"memory_mb"): run(["id"],Path(d),memory_mb=1)
 def test_wall_timeout_bounds_are_validated(self):
  with tempfile.TemporaryDirectory() as d,patch("qce.engine.doctor") as doc:
   doc.return_value.ready=True; doc.return_value.selected_distribution="Ubuntu"
   with self.assertRaisesRegex(QCEError,"timeout"): run(["id"],Path(d),timeout=500)
if __name__=="__main__": unittest.main()
