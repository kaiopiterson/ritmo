"""Verify key preservation in a disposable workspace folder, never production."""
import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ritmo_audio_configuration', root/'scripts/configurar-audio.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
with tempfile.TemporaryDirectory(prefix='audio-config-check-', dir=root/'test-results') as directory:
    temporary = Path(directory).resolve()
    assert temporary.is_relative_to((root/'test-results').resolve())
    module.ROOT = temporary
    def run(*args):
        sys.argv = ['configurar-audio.py', *args]
        with contextlib.redirect_stdout(io.StringIO()):
            module.main()
    def key():
        return next(line for line in (temporary/'.env.audio').read_text().splitlines() if line.startswith('AUDIO_STORAGE_KEY='))
    run(); original = key()
    run(); assert key() == original
    run('--habilitar'); assert key() == original and 'AUDIO_CAPTURE_ENABLED=true' in (temporary/'.env.audio').read_text()
    run('--pausar'); assert key() == original and 'AUDIO_CAPTURE_ENABLED=false' in (temporary/'.env.audio').read_text()
    content = (temporary/'.env.audio').read_text().replace(original, 'AUDIO_STORAGE_KEY=invalid')
    (temporary/'.env.audio').write_text(content)
    try:
        run('--habilitar')
    except SystemExit:
        pass
    else:
        raise AssertionError('Invalid existing key was silently replaced')
    assert (temporary/'.env.audio').read_text() == content
print('Disposable audio configuration passed: key preserved through activation/pause; malformed key refused; production untouched.')
