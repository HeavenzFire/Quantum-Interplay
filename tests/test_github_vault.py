import json
import tempfile
import unittest
from pathlib import Path
from tools.github_vault import VaultError, create_snapshot, verify_snapshot

class GitHubVaultTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
  self.source=self.root/"source"; self.repo=self.root/"repo"
  self.source.mkdir(); self.repo.mkdir(); (self.repo/".git").mkdir()
  (self.source/"results.json").write_text('{"accuracy":0.9}\n',encoding="utf-8")
 def tearDown(self): self.temp.cleanup()
 def test_snapshot_hashes_and_verifies(self):
  snapshot=create_snapshot(self.source,self.repo); manifest=verify_snapshot(snapshot)
  self.assertEqual(manifest["file_count"],1); self.assertEqual(manifest["files"][0]["path"],"results.json")
 def test_excludes_credentials_and_caches(self):
  (self.source/".env").write_text("TOKEN=not-for-upload",encoding="utf-8")
  cache=self.source/"__pycache__"; cache.mkdir(); (cache/"x.pyc").write_bytes(b"junk")
  manifest=verify_snapshot(create_snapshot(self.source,self.repo))
  self.assertEqual([x["path"] for x in manifest["files"]],["results.json"])
 def test_refuses_detected_secret(self):
  (self.source/"config.txt").write_text('access_token="abcdefghijklmnop123456"\n',encoding="utf-8")
  with self.assertRaises(VaultError): create_snapshot(self.source,self.repo)
 def test_detects_tampering(self):
  snapshot=create_snapshot(self.source,self.repo); (snapshot/"results.json").write_text("changed",encoding="utf-8")
  with self.assertRaises(VaultError): verify_snapshot(snapshot)
 def test_rejects_unsafe_manifest_path(self):
  snapshot=create_snapshot(self.source,self.repo); p=snapshot/"manifest.json"
  m=json.loads(p.read_text(encoding="utf-8")); m["files"][0]["path"]="../escape"; p.write_text(json.dumps(m),encoding="utf-8")
  with self.assertRaises(VaultError): verify_snapshot(snapshot)

if __name__=="__main__": unittest.main()
