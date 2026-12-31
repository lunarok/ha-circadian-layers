<img src="docs/logo.svg" alt="" width="96" align="right">

# Circadian Layers

> **Version 2.0.** Rooms and lamps are configured from the UI; each room
> exposes its target and decision as entities and its lamps are driven, with
> manual control detection, daylight compensation and a dashboard card. Default
> values follow the cited references and can be adjusted per household and per
> room.

Circadian Layers is a Home Assistant integration that lights each room **just
enough, in the right white, at the right time**. It computes a light target that
follows the sun and circadian recommendations (Brown et al., *PLOS Biology*,
2022), then splits it between the lamps of the room according to their **real
output in lumens** and their **layer**:

| Layer | Examples | When it leads |
|---|---|---|
| `ceiling` | ceiling lights, downlights | sun high |
| `ambient` | floor and table lamps, wall lights | low sun and evening |
| `task` | desk lamp, under-cabinet light | when switched on, or in the Work scene |
| `night` | night lights, low amber strips | night |

Light comes from above during the day and moves down in the evening, with
smooth transitions.

Outdoor areas (garden, terrace, parking) get a fixed level and warm white, only
when it is dark, on detection and/or a schedule. Rooms without a light sensor of
their own can borrow one, or fall back on a household chain (weather station,
cloud cover, sun), and rooms of one open space can be linked.

Each room can have its own bedtime and wake-up time, fixed or from an entity. In a
bedroom, **Wake on first motion** keeps the lights off and the presence sensors in
night mode after the wake-up time until someone actually moves.

A large room can have several **zones** (a dining corner, a reading corner…),
each with its own lamps, sensors and settings, while staying a single Home
Assistant area. Actions on the area apply to all its zones; their `zone` field
targets a single corner.

## Documentation

User guide: [English](docs/user-guide/en.md) · [Français](docs/user-guide/fr.md) ·
[Deutsch](docs/user-guide/de.md) · [Español](docs/user-guide/es.md) ·
[Português](docs/user-guide/pt.md) · [Bahasa Indonesia](docs/user-guide/id.md) ·
[Euskara](docs/user-guide/eu.md)

The interface is translated into the same seven languages.

## How the engine works

1. **Target of the moment**: comfort lux for the room usage, colour temperature
   from the sun, then a circadian cap on melanopic EDI before bedtime
   (*moderate* profile by default: 30 lx EDI three hours before bedtime, down to
   10 lx one hour before; *strict* profile: 10 lx from three hours before; or a
   *custom* profile with your own values).
2. **Layer weights** from sun elevation, the evening window and the night.
3. **Lumens to produce** = lux × area ÷ utilisation factor.
4. **Distribution**: per layer, then per lamp in proportion to its lumens (even
   light) or primary lamp first; saturation spills to other layers; lamps that
   would go below their minimum dimming level are switched off or held at it.

The engine (`custom_components/circadian_layers/engine/`) is pure Python and
does not import Home Assistant. Default values live in `engine/defaults.py`;
the user guide lists them with their sources.

## Development

```bash
pip install -r requirements_test.txt
pytest
ruff check . && ruff format --check .
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Every change that adds or changes a
label or a behaviour must update the translations and the user guide in all seven
languages; the tests fail otherwise.

## Releasing

1. In a pull request, bump `version` in `custom_components/circadian_layers/manifest.json`
   (semantic versioning; `0.x` while in development).
2. Once merged, the **Release** workflow starts on its own (it runs on every
   push to `main` that changes `manifest.json`). If the tag `v<version>` already
   exists, it does nothing. You can still start it by hand from
   **Actions → Release → Run workflow** on `main`, for example to tick
   *pre-release* for a beta or to add a short text above the notes.
3. The workflow tags `v<version>`, publishes the GitHub release with notes
   generated from the merged pull requests (grouped by label, see
   `.github/release.yml`) and attaches `circadian_layers.zip`, which HACS installs.
   If `docs/release-notes/<version>.md` exists (written in the same pull request),
   its text is shown above the generated notes: use it for a major version or
   whenever the pull request titles are not enough for users.

## Credits

Inspired by [Adaptive Lighting](https://github.com/basnijholt/adaptive-lighting)
(Apache 2.0), HCL Lighting, Calm and Magic Areas. No code was copied.

## License

GPL-3.0. See [LICENSE](LICENSE).
