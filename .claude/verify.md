# Verify-Kontrakt: ha-average (Fork)

Fork von `Limych/ha-average`, Home-Assistant-Custom-Integration `average`.
Remotes: `upstream` (Limych), `origin` (martinhoess/ha-average).
Zielzustand: `main` besteht aus dem Upstream-Tag `2.4.0` und den Fork-Commits darauf, je Release mindestens einer
(`git log --oneline 2.4.0..main`). Gearbeitet wird auf `feat/…`/`fix/…`, nach `main` geht es per Fast-Forward.
Gepushte Commits werden nicht mehr gefaltet.

## Test

Python 3.14.2 oder neuer kommt von uv. Einmalig:

```
uv venv --python 3.14 && uv sync --group test
```

Prüflauf:

```
uv run python -m pytest -q -p no:cacheprovider
```

Erwartet: alle grün (Stand 15.12.: 46), darunter `tests/test_fork.py` (20), `tests/test_upstream_bugs.py` (13) und die Upstream-Tests
`tests/test_sensor.py`, `tests/test__init.py`. Getestet wird gegen HA 2026.12.2
(`override-dependencies` in `pyproject.toml`, Probe: `uv run python -c "import homeassistant.const as c; print(c.__version__)"`).
`pytest-homeassistant-custom-component` 0.13.375 ist für HA 2026.10 gebaut, neuere gibt es auf PyPI nicht
(Stand 15.12.). Die zwei Unterschiede überbrückt `tests/ha_compat.py`, das `addopts` per `-p` als erstes Plugin lädt.
Deshalb `python -m pytest`: nur so liegt das Repo im Importpfad, bevor die Plugins laden. Ein nacktes `uv run pytest`
bricht mit `No module named 'tests'` ab. Der Code nutzt APIs ab 2026.11 (`async_unload_platforms_or_raise`),
Mindestversion in `hacs.json` ist 2026.12.0.

## CI

Im Fork laufen nur `hacs.yml` und `hassfest.yml` (Prüfung auf GitHub). Die Upstream-Workflows für Tests,
Release-Zip, CodeQL und Issue-Lock sind entfernt; getestet wird nach diesem Kontrakt.
`hacs.yml` lässt die Lizenzprüfung aus (`ignore: "license"`): HACS verlangt eine OSI-anerkannte Lizenz,
CC BY-NC-SA ist keine. Beide Läufe müssen nach einem Push grün sein
(`gh run list --repo martinhoess/ha-average --commit "$(git rev-parse HEAD)"`, je Workflow und Ref ein Lauf).

## Rückweg zu Upstream

YAML ohne `validate` muss sich verhalten wie Upstream. Gewollte Abweichungen sind nur Fehlerkorrekturen:
Anmeldung über `async_at_start` mit Listener-Abbau beim Neuladen, Quelle ohne Temperatur-Einheit, und die
Upstream-Fehler, die `tests/test_upstream_bugs.py` je mit einem Test belegt (vor der Korrektur alle rot).
Die Upstream-Tests laufen deshalb auch gegen den unveränderten Tag:

```
R=$PWD; W=$(mktemp -d) && git worktree add -q --detach "$W" 2.4.0 && cp tests/test_sensor.py tests/test__init.py tests/ha_compat.py "$W"/tests/ \
  && cp pyproject.toml "$W"/ && (cd "$W" && grep -q '"version": "2.4.0"' custom_components/average/manifest.json \
      && UV_PROJECT_ENVIRONMENT="$R/.venv" uv run --no-sync python -m pytest -q -p no:cacheprovider tests/test_sensor.py tests/test__init.py); \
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
