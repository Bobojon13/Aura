from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import os, sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import brain, providers, main

class AuraTests(TestCase):
    def setUp(self):
        self.p=mock.patch.object(brain,"load_env"); self.p.start(); self.addCleanup(self.p.stop)
        self.p=mock.patch.object(providers,"load_env"); self.p.start(); self.addCleanup(self.p.stop)
        self.msg=[{"role":"user","content":"2+2"}]
    def test_network_default_off(self):
        with mock.patch.dict(os.environ,{},clear=True), mock.patch.object(brain,"provider_ask") as a:
            self.assertIsNotNone(brain.ask(self.msg)[1]); a.assert_not_called()
    def test_explicit_allowlist(self):
        with mock.patch.dict(os.environ,{"AURA_ALLOW_NETWORK":"1"},clear=True), mock.patch.object(brain,"provider_ask") as a:
            self.assertIsNotNone(brain.ask(self.msg)[1]); a.assert_not_called()
    def test_public_only(self):
        with mock.patch.dict(os.environ,{"AURA_ALLOW_NETWORK":"1","AURA_ALLOWED_PROVIDERS":"groq"},clear=True), mock.patch.object(brain,"provider_ask") as a:
            self.assertIsNotNone(brain.ask([{"role":"user","content":"test@example.org"}])[1]); a.assert_not_called()
    def test_fallback_on_limit(self):
        with mock.patch.dict(os.environ,{"AURA_ALLOW_NETWORK":"1","AURA_ALLOWED_PROVIDERS":"groq,claude","AURA_FALLBACK":"claude"},clear=True), mock.patch.object(brain,"provider_ask",side_effect=[(None,"Ошибка API HTTP 429."),("4",None)]) as a:
            self.assertEqual(brain.ask(self.msg),("4",None)); self.assertEqual(a.call_count,2)
    def test_no_fallback_on_denial(self):
        with mock.patch.dict(os.environ,{"AURA_ALLOW_NETWORK":"1","AURA_ALLOWED_PROVIDERS":"groq,claude","AURA_FALLBACK":"claude"},clear=True), mock.patch.object(brain,"provider_ask",return_value=(None,"Ошибка API HTTP 403.")) as a:
            self.assertIsNotNone(brain.ask(self.msg)[1]); self.assertEqual(a.call_count,1)
    def test_base_validation(self):
        u="https://api.groq.com/openai/v1"
        self.assertTrue(providers.allowed_base(u,u))
        for x in ["http://api.groq.com/openai/v1","https://api.groq.com.evil.test/openai/v1","https://api.groq.com@evil.test/openai/v1","https://api.groq.com/openai/v1?q=1"]:
            self.assertFalse(providers.allowed_base(x,u))
    def test_memory(self):
        with TemporaryDirectory() as t, mock.patch.object(main,"DB",Path(t)/"memory"/"aura.db"):
            main.initialize(); main.save("user","local only"); self.assertEqual(main.get_history(),[{"role":"user","content":"local only"}])
    def test_catalog(self):
        self.assertIn("groq",providers.PROVIDERS); self.assertEqual(len(providers.PROVIDERS),6)
