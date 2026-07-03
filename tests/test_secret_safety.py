import unittest, inspect
from pathlib import Path
import scripts.market_watch as mw
import scripts.execution as ex
class SecretSafetyTests(unittest.TestCase):
    def test_market_watch_forbidden_env_names(self):
        self.assertIn('SOLANA_PRIVATE_KEY_BS58', mw.FORBIDDEN_ENV)
        self.assertIn('SOLANA_PRIVATE_KEY_BS64', mw.FORBIDDEN_ENV)
    def test_market_watch_does_not_call_private_loader(self):
        src=inspect.getsource(mw)
        self.assertNotIn('secretKey()', src)
        self.assertNotIn('SOLANA_PRIVATE_KEY_BS58)', src)
    def test_execution_helper_loads_secret_only_in_execution_path(self):
        src=(Path(__file__).resolve().parents[1]/'scripts/execution_helper.cjs').read_text()
        self.assertIn('function privateKeyBytes()', src)
        self.assertIn('SOLANA_PRIVATE_KEY_BS58', src)
        self.assertNotIn('console.log(process.env.SOLANA_PRIVATE_KEY', src)
if __name__=='__main__': unittest.main()
