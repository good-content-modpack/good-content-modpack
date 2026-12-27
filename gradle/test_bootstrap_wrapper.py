import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


WRAPPER = Path(__file__).with_name('bootstrap-wrapper.py')
SPEC = importlib.util.spec_from_file_location('bootstrap_wrapper', WRAPPER)
bootstrap = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bootstrap)
CANONICAL = (WRAPPER.parent / 'wrapper/gradle-wrapper.properties').read_bytes().replace(b'\r\n', b'\n')


class WrapperPropertiesTest(TestCase):
    def test_checked_in_format_and_windows_newlines(self):
        self.assertEqual(bootstrap.wrapper_version(CANONICAL), '8.8')
        self.assertEqual(bootstrap.wrapper_version(b'# wrapper\r\n' + CANONICAL.replace(b'\n', b'\r\n')), '8.8')

    def test_rejects_invalid_properties_before_cache_or_network(self):
        duplicate = next(line for line in CANONICAL.splitlines() if line.startswith(b'distributionUrl='))
        bad_inputs = (
            CANONICAL + duplicate + b'\n',
            CANONICAL.replace(b'networkTimeout=', b'networkTimeout ='),
            CANONICAL.replace(b'networkTimeout=10000', b'networkTimeout=1000'),
            CANONICAL.replace(b'distributionSha256Sum=', b'# distributionSha256Sum='),
        )
        for present in (False, True):
            for index, data in enumerate(bad_inputs):
                with self.subTest(cached=present, input=index), TemporaryDirectory() as temp:
                    root = Path(temp)
                    wrapper = root / 'gradle/wrapper'
                    wrapper.mkdir(parents=True)
                    (wrapper / 'gradle-wrapper.properties').write_bytes(data)
                    jar = wrapper / 'gradle-wrapper.jar'
                    if present:
                        jar.write_bytes(b'unit-test stand-in')
                    with patch.object(bootstrap, 'digest', return_value=bootstrap.WRAPPERS['8.8']) as digest, \
                            patch.object(bootstrap.urllib.request, 'urlopen') as fetch:
                        with self.assertRaises(RuntimeError):
                            bootstrap.main(root)
                        digest.assert_not_called()
                        fetch.assert_not_called()
                    self.assertEqual(jar.exists(), present)
                    if present:
                        self.assertEqual(jar.read_bytes(), b'unit-test stand-in')

    def test_valid_cached_wrapper_still_checks_exact_bytes(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            wrapper = root / 'gradle/wrapper'
            wrapper.mkdir(parents=True)
            (wrapper / 'gradle-wrapper.properties').write_bytes(CANONICAL)
            jar = wrapper / 'gradle-wrapper.jar'
            jar.write_bytes(b'unit-test stand-in')
            with self.assertRaisesRegex(RuntimeError, 'unexpected bytes'):
                bootstrap.main(root)
            with patch.object(bootstrap, 'digest', return_value=bootstrap.WRAPPERS['8.8']) as digest, \
                    patch.object(bootstrap.urllib.request, 'urlopen') as fetch:
                bootstrap.main(root)
                digest.assert_called_once_with(b'unit-test stand-in')
                fetch.assert_not_called()
