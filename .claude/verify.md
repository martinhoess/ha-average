# Verify-Kontrakt: ha-average (Fork)

Fork von `Limych/ha-average`, Home-Assistant-Custom-Integration `average`.
Remotes: `upstream` (Limych), `origin` (martinhoess/ha-average).
Zielzustand: der Fork-Stand liegt als genau ein Commit auf dem Upstream-Tag `2.4.0` auf `main`. Gearbeitet wird
auf `feat/…`/`fix/…`, gefaltet wird nach dem Live-Beleg.

## Test

Python 3.14.2 oder neuer kommt von uv. Einmalig:

```
uv venv --python 3.14 && uv sync --group test
```

Prüflauf:

```
uv run pytest -q -p no:cacheprovider
```

Erwartet: alle grün (Stand 15.12.: 46), darunter `tests/test_fork.py` (20), `tests/test_upstream_bugs.py` (13) und die Upstream-Tests
`tests/test_sensor.py`, `tests/test__init.py`. `pytest-homeassistant-custom-component` 0.13.375 bringt
HA 2026.10.4 mit, neuere gibt es auf PyPI nicht (Stand 15.12.). Gegen HA 2026.12 läuft es nicht
(`_clear_logger_overwrites` fehlt dort), deshalb belegt der Live-Test auf der Testinstanz den Stand 2026.12. Der Code
bleibt mit beiden Ständen verträglich: `async_setup_entry` gibt `True` zurück, das 2026.12 für Custom-Integrationen
ohne Meldung erlaubt und 2026.10 verlangt.

## CI

Im Fork laufen nur `hacs.yml` und `hassfest.yml` (Prüfung auf GitHub). Die Upstream-Workflows für Tests,
Release-Zip, CodeQL und Issue-Lock sind entfernt; getestet wird nach diesem Kontrakt.

## Rückweg zu Upstream

YAML ohne `validate` muss sich verhalten wie Upstream. Gewollte Abweichungen sind nur Fehlerkorrekturen:
Anmeldung über `async_at_start` mit Listener-Abbau beim Neuladen, Quelle ohne Temperatur-Einheit, und die
Upstream-Fehler, die `tests/test_upstream_bugs.py` je mit einem Test belegt (vor der Korrektur alle rot).
Die Upstream-Tests laufen deshalb auch gegen den unveränderten Tag:

```
R=$PWD; W=$(mktemp -d) && git worktree add -q --detach "$W" 2.4.0 && cp tests/test_sensor.py tests/test__init.py "$W"/tests/ \
  && cp pyproject.toml "$W"/ && (cd "$W" && grep -q '"version": "2.4.0"' custom_components/average/manifest.json \
      && UV_PROJECT_ENVIRONMENT="$R/.venv" uv run --no-sync pytest -q -p no:cacheprovider tests/test_sensor.py tests/test__init.py); \
  rc=$?; git worktree remove --force "$W"; (exit $rc)
```

Erwartet: `13 passed`, Exit 0. Die `grep`-Zeile sichert zu, dass im Worktree Upstream-Code liegt.

## Version

Steht in `custom_components/average/manifest.json`, `custom_components/average/const.py` (`VERSION`) und
`pyproject.toml` und muss gleich sein. Schema `<upstream>.1xx`, derzeit `2.4.0.103`. Der Release-Tag
entspricht exakt der Manifest-Version.

```
python3 -c "import json,re,tomllib;m=json.load(open('custom_components/average/manifest.json'))['version'];p=tomllib.load(open('pyproject.toml','rb'))['project']['version'];c=re.search(r'VERSION: Final = \"(.+)\"',open('custom_components/average/const.py').read())[1];assert m==p==c,(m,p,c);print(m)"
```

## Ausrollen

`hacs.json` hat kein `zip_release`: der Marketplace lädt `custom_components/average` aus dem Release-Tag.
Release = Tag `<version>` plus GitHub-Release im Fork. Installation als Custom Repository, danach Neustart
von Home Assistant. Erst auf der Testinstanz, auf der Produktivinstanz nicht vor dem Neuaufbau.

## Live-Beleg

Auf der Testinstanz, Sensor per UI aus mindestens zwei Temperaturquellen:

1. Eintrag per Hilfsmittel-Dialog anlegen: Wert erscheint sofort, ohne Neustart.
2. Attribute `used_sources`, `rejected_sources` stimmen mit den Quellen überein.
3. Eine Quelle per Entwicklerwerkzeuge auf `85` setzen: sie landet mit `out of range` in `rejected_sources`.
4. Optionen ändern (z. B. Zeitraum 15 min): Eintrag lädt neu, `system_log/list` ohne Fehler von `average`.
