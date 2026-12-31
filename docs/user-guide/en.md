# Circadian Layers: user guide

> **Status:** version 1.0. The default values follow the references cited
> below and real use; adjust them for your home with the household intensities,
> the evening colour shift and each room's settings. This guide is updated with
> each version.

## What it does

Circadian Layers lights each room **just enough, in the right white, at the
right time**. For every room it computes a light target that follows the sun
and the recommendations on light and sleep (Brown et al., *PLOS Biology*,
2022), then shares that target between the lamps of the room according to
their real output in lumens and their layer.

## Key ideas

### Layers

Each lamp belongs to one layer:

| Layer | Examples | When it leads |
|---|---|---|
| Ceiling | ceiling lights, downlights | sun high |
| Ambient | floor and table lamps, wall lights | low sun and evening |
| Task | desk lamp, under-cabinet light | when switched on, or in the Work scene |
| Night | night lights, low amber strips | night |

Light comes from above during the day and moves down in the evening, with
smooth transitions. A room without a lamp in a layer gives that layer's share
to another layer.

### Light targets per room

Each room has a target in lux, set by its use (hallway, living room, kitchen,
bedroom, office, bathroom, stairs) and its area. The integration turns it into
lumens and shares them between lamps in proportion to their power, so the light
stays even. A lamp can be marked as the *primary* lamp of its layer: it is used
first, the others top it up. Lamps never go below their minimum dimming level,
where many of them flicker.

The option **occupant with higher light needs** raises a room's targets by 50 %,
for example for someone with low vision.

Three intensities, in % of the default targets, set how bright the light is:
**Morning intensity** (after the wake-up, while the sun is still low; it fades
into the day before the morning ends), **Day intensity** and **Evening
intensity**. They are household settings (integration options, 100 % by
default) and may go above 100 % for more light. Each room can replace any of
them with its own value in its settings; leave the room field empty to use the
household one. In the evening, the circadian ceiling still applies, so a high
evening intensity may be trimmed.

The integration options also have an **Evening colour shift** in kelvin: it
moves the evening colour ceilings and the night colour of every room, so −300 K
makes all evenings and nights warmer.

**Coldest white** (optional, in the integration options) caps the colour
temperature of every room, for example 4000 K for whoever finds 5000 K at noon
too cold; a room can set its own in its settings. Empty: no ceiling.

A room can also have its own **bedtime** (optional, for example a child's room).
When set, that room's evening, colour and night follow it; otherwise the room
follows the household bedtime. Sleep mode, the household phase and the bedtime
service stay household-wide.

The target follows the day. It starts going down as the sun sets (70 % of the
way to the evening value at the end of dusk) and reaches the evening value 1 hour
before bedtime. In the evening the light moves down: when the ambient lamps are
at full power, the ceiling makes up less and less for them, and not at all in
the last hour before bedtime, so the room gets dimmer rather than lit from
above.

### Circadian profiles

In the evening, the integration limits the light that reaches the eyes, measured
as *melanopic EDI* (the part of light that affects sleep):

| Profile | 3 h before bedtime | 1 h before bedtime | Night |
|---|---|---|---|
| Strict | 10 lx | 10 lx | 1 lx in bedrooms, 10 lx elsewhere |
| Moderate (default) | 30 lx | 10 lx | 3 lx in bedrooms, 10 lx elsewhere |

With the moderate profile, the Task layer is not limited, so you can still see
your work surface. The colour temperature also goes down: at most 2400 K
3 hours before bedtime and 2200 K from one hour before. Once the sky is dark
it already follows the sun down to 2200 K.

Presence never switches task lamps on: a desk lamp lights only when someone
switches it on (it then follows the room's brightness and colour and goes off
with the room), or in the Work and Cleaning scenes.

One exception: in a room with ceiling and task lamps but no ambient lamp,
the task lamps stand in for the missing ambient lamps in the evening. Presence
then lights them too, gently: they get nothing before the evening, then more
and more of the light as bedtime nears, while the ceiling fades out (for
example under-cabinet lights taking over from kitchen downlights). They do the
same in a linked room's dim light and at night without a night light. This
light stays under the evening limit, even with the moderate profile. In the
room's decision sensor, `share_from` shows for each lamp the share of the light
it carries for a layer the room lacks (for example `ambient: 0.4`).

A third profile, **Custom**, uses your own values: the light limit 3 hours
and 1 hour before bedtime, the coldest white allowed at those two moments, the night
limits (bedrooms and other rooms), the night colour, and whether task lamps are
exempt. Choose it in the household settings; its values are asked on the next
page and start from the moderate profile's. A room can use another profile than
the household's in its settings (empty: the household's).

### Day phases

- **Night**: from bedtime until the first presence detected after the wake time
  (7:00 by default). Without any presence, the night ends 3 hours after the
  wake time.
- **Morning**: after waking, while the sun is low and rising.
- **Day**: the rest of the day.
- **Evening**: the 3 hours before bedtime.

### Night and wake-up

The household has one bedtime and one wake time. A room may have its own (**Room
bedtime**, **Room wake-up time**), fixed or read from an entity; an empty field
follows the household. The room's light, its sensor settings by period and the
option below all use the room's times.

**Wake on first motion** (room option, off by default) suits bedrooms. Without
it, a presence radar goes back to its day mode as soon as the night ends, sees
the person still asleep and lights the room. With it, from the wake-up time on:

- the room leaves the night for its light targets as usual, but its sensor
  settings stay on their night value and presence does not switch it on
  (**Decision** shows *Waiting for a first motion*);
- the first **new** detection wakes the room: the day values are sent and
  presence lights it again. A detection already in progress at the wake-up time
  does not count. A sleeper who turns over does count: give the radar a night
  mode or sensitivity that ignores small movements;
- without any motion, the room wakes up anyway after the **Maximum delay without
  motion** (3 hours by default);
- a room already lit at the wake-up time keeps its night light until then.

The option also works without sensor settings by period: the room then only
waits for a new detection. Lamps switched on by hand work as usual. A restart
during the wait does not wake the room.

**Times from a schedule.** Each bedtime and wake time accepts an `input_datetime`
or a time sensor, for example one schedule for the household and one per room
with working days and holidays. While it gives a time, it comes before the fixed
one; otherwise the room's fixed time applies, then the household's. An entity
unavailable for more than an hour is reported in Repairs. With a sensor that
gives a date and a time (next alarm), a value for the next day only applies from
the bedtime before it.

When a room with the option wakes up, Home Assistant fires the
`circadian_layers_room_awake` event, with `room`, `area_id`, `at` (time) and
`cause` (motion or max_delay).

## Installation

1. In HACS, open the menu (⋮) > **Custom repositories**.
2. Add `https://github.com/lunarok/ha-circadian-layers` with the type
   **Integration**.
3. Search for **Circadian Layers**, download it, then restart Home Assistant.

## Configuration

Everything is done in the user interface, without YAML.

1. **Settings > Devices & services > Add integration > Circadian Layers.** Enter
   the household settings: bedtime, wake time (the night ends at the first
   presence detected after it) and circadian profile. You can change them later
   with **Configure**.
2. **Add a room** from the integration page. Pick a Home Assistant area, then
   its use and floor area, and optionally its own switch-off delay (empty: the
   household one, 2 min by default). Presence sensors (motion, occupancy,
   presence) and the light sensor found in the area are already selected. Two
   options: **occupant with higher light needs** and what to do **at night
   without a night light** (dim ambient light or no light).
3. **Lamps** are attached automatically: every light of the area joins the
   room. A light whose output is found in the device (for example "806 lumen"
   in a Zigbee2MQTT model, or "ceiling" in the name) is used by the automations
   right away; a hidden light (status LED) or one whose output is unknown is
   attached but left off. Check them in **Change the room > Lamps**: ✓ = used
   by the automations, ✗ = left alone. For each lamp: **Used by the
   automations**, layer, light output in lumens (or the watts and lamp type, to
   estimate it), **primary lamp** of its layer, **minimum level** and **dimming
   curve**. A light outside the area can be attached there too. A lamp left off
   is never switched, never checked against Adaptive Lighting and never
   suggested again.

Declare either a light group or its members, never both: the integration refuses
the second one, because each lamp would receive two commands.

Optional room settings: **Automatic lighting from / until** (a daily window,
which may cross midnight) and **Only when this is on** (a binary sensor, helper,
switch or schedule, for example "morning routine done"). Outside them, presence
does not switch the room on; a room already lit stays lit until it empties.
Lamp option: **Use red instead of warm white at night**, for colour lamps.

**Lamps that cannot dim** (a relay or wall switch module, colour mode `onoff`)
only receive on and off, never a brightness or a colour. The dimmable lamps of
their layer are used first; an on/off lamp goes on, at full output, only when
what is still needed reaches its **minimum need** (its whole output by default),
so it never gives more light than needed; lower it to accept some excess. Otherwise it stays off
and its share goes to the other layers: a big mirror light stays off on a dim
evening. Lamps that dim without colour temperature never receive a colour.
**Number of lamps**: for a group of identical lamps, enter the output of one
lamp and the number of lamps (counted for you for a Home Assistant light
group). A lamp that does not answer (unavailable) is left out of the plan until
it comes back: the other lamps make up for it.

**Outdoor rooms** (use **Outdoor**: garden, terrace, front, parking) do not
follow the circadian curve. A second form asks for: what switches them on
(**Detection**, **Schedule**, or **Schedule and detection**: reduced level
during the schedule, full level on detection), the **level** (60 % of each
lamp's output by default, constant all night), a **reduced level** used after
an optional time (for example 23:00) and in the schedule without detection, a
fixed **colour temperature** (2700 K by default, 2200 to 3000 K) and the
darkness threshold. They are only lit when it is dark: light sensor below 20 lx
(daylight again above 50 lx), or, without a sensor, sun below −2°. The schedule
runs from **Schedule from** (empty: as soon as it is dark) to **Schedule until**
(empty: until daylight), whatever the presence or the pause while away; it
switches the lamps off when it ends. Floor area and night light settings are
ignored outdoors, and there is no melanopic EDI.

**Fallback light sensors.** A room reads, in this order: its own light sensor;
its **fallback light sensor** (for example the kitchen sensor for the hallway);
then the household chain set in **Configure > Fallback light sensors** (for
example the weather station, the cloud cover, then `sun.sun`), unless the room
turns **Use the household fallback sensors** off. The first one that answers is
used; a sensor unavailable, unknown or silent for 30 minutes (household
setting) is skipped until it reports again. Each sensor of the chain says how
its value becomes lux: lux (with a factor and an offset), irradiance in W/m²
(about 120 lx per W/m²), a 0-100 % level (two points), cloud cover combined
with the sun, or the sun alone. Chain sensors measure outdoor light: an indoor
room only gets its **outdoor light reaching the room** share (2 % by default).
A sensor that also sees the lamps of another room (a borrowed sensor, or one
shared by several rooms) only decides whether to switch on: while that room's
lamps are on, the value read before is kept, for 30 minutes at most, then the
next source is used. Lamp levels are never checked against the sensor. The
**Decision** sensor shows the source in use (`measured_lux_source`: entity,
rank 0 for the room's sensor, 1 for its fallback, 2 and more for the chain, and
whether the value is held), `measured_lux_raw`, `measured_lux` and
`fallback_since`. With an empty chain, nothing changes for existing rooms.

**Open spaces.** Rooms that form one space (living room, dining table,
veranda) are linked with **Same open space as** in either room's settings. The
lamps of a linked room do not count as daylight on this room's sensor: while
they are on, the value read before is kept, as for a shared sensor. And while a
linked room is occupied and lit, an empty room of the space that is dark gets
**Light next to an occupied linked room** (20 % of its target by default, on its
ambient lamps; 0 turns it off), and goes off with that room. The **Decision**
sensor then shows "Linked room lit".

**Several corners in one room.** A room can have several zones, for example a
living room with a dining corner and a reading corner, each with its own lamps,
sensors and settings, without a Home Assistant area per corner. **Add a room**,
choose the same area, name the zone and pick its **Zone lamps**; enter the floor
area of the corner, not of the whole room. The room without a zone name is the
main zone: it keeps its entities and all the lamps the zones have not taken. A
lamp belongs to one zone only and keeps its settings when it changes zone; a
lamp or sensor added to the area later is suggested for the main zone. Removing
a zone gives its lamps back to the main zone.

Each zone has its own device, named after it, in the room's area
(`switch.living_room_dining_corner_automation`), and the dashboard card shows it
as "Living room · Dining corner". Presence only acts on its own zone. As the
zones share one space, the lamps of the others do not count as daylight on a
zone's light sensor: while they are on, the value read before is kept, as for
linked rooms. For a soft light in the empty corners next to an occupied one,
also link them with **Same open space as**. To change the name or the lamps:
**Change the room > Zone lamps**.

The actions **Set the scene**, **Give lamps back to automatic** and
**Recalibrate the lamps** apply to every zone of the areas given; their `zone`
field limits them to some zones, by name (`main` for the main zone). The events
`circadian_layers_manual_control` and `circadian_layers_room_awake` have a
`zone` key, empty for the main zone. Repairs reports a zone lamp that left the
area (it is taken out of the zone) or that was deleted, disabled or renamed.

To turn separate Home Assistant areas into zones of one room:

1. Note the settings of the room to merge (sensors, levels, sensor settings by
   period).
2. Move its devices to the Home Assistant area of the main room.
3. Add a room on that area: name the zone, choose the lamps and turn on **Move
   the lamps from their other zone**, so that they keep their settings. Then
   enter the settings you noted.
4. Delete the old room, which Repairs now reports as having no active lamp.

**Lamp groups** (Zigbee2MQTT, deCONZ or Home Assistant groups): see
*Zigbee networks and groups* in *Light control*.

**Lamps with an accent light** (an RGB ring around a white ceiling panel, for
example AwoX): a colour lights the ring instead of the panel. The lamp option
**White only** sends them only a colour temperature, held at their warmest, and
never a colour (nor red at night). It is on by default for known makers.

**LED strips that stay dark when switched on.** Some LED strip controllers do
not light when they are switched on from off with a transition, at a low level:
Home Assistant shows them on, at the right brightness, but they stay dark. The
lamp option **Switch on without transition** sends the command that switches
the lamp on without any transition, also when it is switched on from an app, a
button or a voice assistant; the gradual adaptation and the switch-off keep
theirs. For a lamp that does not light directly at a low level even without
transition, the **start level** (empty by default) switches it on at that level
first, then takes it down to its target 1.5 s later. Once on, it goes down to its
minimum level as usual.

**Sensors that only report changes.** Many presence sensors send their light
level only when it changes: in a dark empty room they may stay silent for hours
while working. A light sensor counts as frozen only when neither it nor another
sensor of the same device (occupancy, last seen…) has reported for the delay.
Each room can set its own delay (**Light sensor frozen after**, empty: the
household one); 0 means never frozen: only an unavailable sensor sends the room
to its fallbacks.

**Sensor settings by period.** Many presence radars have a mode, a
sensitivity or a delay that suits the day but not the night: a "presence" mode
keeps someone still on the sofa, but at night it keeps the room occupied for
hours for a sleeper or a sleeping pet. **Change the room > Sensor settings by
period** gives a `select` or `number` entity (zero, one or several lines) a
**day value** and a **night value**, for example `general_model` by day and
`basic_detection` by night. The night value is sent when the room enters its
night (its bedtime, or sleep mode), the day value when the night ends (first
presence after the wake time); each is sent again once 30 s later, because many
of these settings are write-only and the entity shows the last value sent, not
what the device holds. The form only accepts options of the `select`, or
numbers within the limits of the `number`. A setting changed by hand stays until
the next switch. At start-up and after a restart of the integration, the value of the
current period is sent only if it differs from the last one sent. An unavailable
entity gets its value when it comes back (warning in the log). The **Decision**
sensor shows `sensor_settings`: current period and last switch (time, and per
entity `ok`, `failed` or `waiting`). Presence is still computed from the same
detectors. Note that the night starts at bedtime: in a living room, a still
person watching TV after bedtime is no longer seen in a motion-only mode; give
that room a later bedtime if needed.
With **Wake on first motion**, the day value waits for that motion (see *Night and wake-up*).

Changes to the settings, rooms or lamps apply 2 seconds after the last one is
saved: the integration then restarts once, and its entities are briefly
unavailable. Several changes in a row cost a single restart.

## Entities

Each room gets a **Circadian Layers** device placed in its area, so the
entity names start with the room name.

The room switches are configuration entities: switching the whole area off
("turn off the bedroom" from a voice assistant, the app or a button) turns its
lights off but leaves these switches as they are.

- **Automation**: whether the integration manages the room at all. Off, it
  leaves every lamp alone, even one switched on by hand. To stop only presence
  lighting, turn **Motion lighting** off instead.
- **Adopt external switching**, **Motion lighting** and **Circadian tracking**:
  three switches, on by default, that scenarios can change. See Light control.
- **Detector: …**: one switch per presence sensor, in the configuration
  section. Turn one off to ignore that sensor, for example a sensor that also
  sees the hallway.
- **Presence**: on while a sensor detects someone, and for the switch-off delay
  after the last detection. A sensor already off when Home Assistant starts does
  not count as a recent presence.
- **Target illuminance**, **Target colour temperature**, **Melanopic EDI** and
  **Requested lumens**: what the room should get right now.
- **Missing lumens** (diagnostic): light the lamps cannot produce. Above zero,
  the room's lamps are too weak for its target.
- **Decision**: why the room is lit or not. Its attributes give the measured
  level, the threshold, the planned output of each lamp and how it is driven
  (`kind`: onoff, brightness, color_temp or color), the lamps that do not
  answer (`unavailable_lamps`), and what keeps the room from switching on when
  it is not allowed (`not_allowed_by`: allow_entity or schedule).
- **Circadian phase** (diagnostic): the phase of the room, with its `bedtime`, its
  `wake_time` and `wake_pending` (true between the wake-up time and the first
  motion).
- **Scene**: normal, cleaning (every lamp at full output), cinema (dim ambient
  light), sleep (night lighting) or work (day level kept in the evening, more
  task light).
- **Intensity** (10 to 200 %, 100 % by default): scales the room's targets at
  once, without restarting the integration, for scenarios (guests, a headache)
  or a dial. The circadian ceiling still applies in the evening.
- **Adaptation** (configuration): brightness and colour (default), brightness
  only or colour only. The part left out is never sent, and a change by hand to
  it is not manual control.

Only the **Scene** selector and the **Intensity** are regular entities. The sensors (targets, lumens,
presence, decision) are diagnostic entities and the switches configuration
entities: Home Assistant leaves both out of area cards and generated dashboards,
while automations, scripts and the device page use them as usual.

Household entities: **Sleep mode** (night everywhere), **Pause while away** and
**Circadian phase**, whose attributes give the hours to bedtime, the sun
elevation and the layer shares.

Values are rounded (1 lx, or 0.1 lx for a melanopic EDI
under 10 lx; 10 K; 10 lm) and only published when they change by at
least 2 % (at least once every 15 minutes), to keep the history database small.
The lamps still follow the exact computation. The detailed attributes of
**Decision** (measured level, threshold, lamps) and **Circadian phase** (hours to
bedtime, sun, layer shares) show the current state only: they are not kept in
the history, and may be up to a minute late. The state itself is always
published at once.

Without a light sensor, the room is treated as dark whenever someone is there.

**Light sensor that does not report lux.** Any numeric sensor can be chosen,
including the "luminance" of presence sensors such as the Tuya TS0601, which use
their own units and read well above zero in the dark. Calibrate it from the
room's **Change the room > Calibrate the light sensor**: the assistant switches
the room's lamps off, then on at 40 % and 100 %, waits for the sensor to settle
and shows its value each time. Enter what a light meter next to the sensor
reads (a phone app is enough), or leave the field empty: without any light meter
value, only the dark background is removed. The result screen shows the
correction `lux = (value − offset) × factor` and its linearity (R²; below 0.95
the sensor is not linear and the correction is approximate) before you save. Do
it in the evening or with the shutters closed; the lamps go back as they were.
The **Decision** sensor shows the raw `sensor_value` and the corrected
`measured_lux`. Changing the sensor in the room settings drops its calibration.
A room that uses another room's sensor, as its own sensor or as a fallback,
keeps the calibration made in that room unless it calibrates the sensor itself.

## Dashboard card

The integration comes with a card for dashboards. It is loaded on its own:
there is no resource to add. Edit a dashboard, choose **Add card** and pick
**Circadian Layers**, or write `type: custom:circadian-layers-card` in a manual
card. If the card is missing after an installation or an update, reload the
page (in the companion app: Settings > Companion app > Debugging > Reset
frontend cache).

The card shows:

- at the top, the **Circadian phase** and the bedtime, with the **Sleep mode**
  and **Pause while away** switches;
- for each room: a bulb lit when the integration lights the room, the
  **Decision**, a presence icon, the target illuminance and colour temperature
  (with a dot of that white), the **Automation** and **Motion lighting**
  switches, the **Intensity** slider and the **Scene**.

Tap a room name to open its **Decision** with the planned output of each lamp,
or the phase to see the hours to bedtime and the layer shares. The labels follow
the language of the Home Assistant user.

Options, in the card's YAML:

| Option | Default | Use |
|---|---|---|
| `title` | none | Title above the card |
| `rooms` | every room | Area ids or room names to show, in this order |
| `show_household` | `true` | Show the phase, the bedtime and the household switches |

## Light control

- **Switching on**: when someone is present and the room is darker than its
  target, the lamps go on at the planned level and colour (1 second fade).
- **Following the day**: while the room is lit, lamps follow the plan every
  minute with a slow fade (30 seconds by default). A command is only sent when the change
  is visible.
- **Staying on**: once lit, the room stays lit while someone is there, even if
  the light sensor now sees enough light, because it sees the lamps themselves.
- **Switching off**: when the room empties (after the switch-off delay), during
  a pause while away, or when no light is planned (at night in a room without
  night light).
- **Colour**: in kelvins for white lamps. Below a lamp's warmest white, colour
  lamps get the same warm white as a colour; white-only lamps stay at their
  warmest.
- **Switching from outside**: a plain on, off or toggle from an app, a voice
  assistant, a button or a wall switch is followed (**Adopt external switching**
  on). A lamp switched on this way gets the room's brightness and colour and
  goes off with the room; it also stays on in a room with no presence sensor. A
  lamp switched off in a lit room stays off.
- **Manual control**: a command that sets a brightness, a colour or an effect
  (or any command when **Adopt external switching** is off) leaves that lamp
  alone. It returns to automatic after the delay set in the household settings
  (**Return to automatic after**, 60 minutes by default) or when the room
  empties. Turning a room's **Automation** switch off leaves its lamps as they
  are. Turning it back on adopts the lamps switched on in the meantime
  (when **Adopt external switching** is on).
- **Motion lighting** off: presence no longer switches the room on or off. Lamps
  already on stay on and keep following the day.
- **Circadian tracking** off: lamps are only switched on and off, without
  computed brightness or colour.
- **Switching on through Home Assistant**: a plain switch-on from an app, a
  voice assistant or a button gets the room's brightness and colour before it
  leaves, so the lamp lights up right away, in one command, instead of showing
  its last setting for a moment. Groups get the brightness this way and the
  colour just after.
- **What a change by hand takes over**: only what changed (household setting
  **A change by hand takes over**). A lamp dimmed by hand keeps following the
  room's colour; a lamp given another colour keeps its share of the room's
  brightness and goes off with the room. Choose **The whole lamp** to leave the
  whole lamp alone, as before.
- **Changes made outside Home Assistant** (a dimmer, the maker's app) on a lit
  lamp count as manual control too, once the lamp's own transition is over. A
  lamp that reports the same colour in another mode (a colour temperature read
  back as xy) is not taken for a change.
- **Sleep mode** gives the lamps changed by hand back to automatic: they follow
  the night.
- **A lamp that comes back on by itself** after being unavailable (a power cut,
  a network loss) is switched off in a room lit by presence when nothing asks
  for light there; in a lit room, or when it was adopted, it gets the room's
  light.

Services:

- **Start bedtime** (`circadian_layers.bedtime`): sleep mode now, or at a given
  time. Sleep mode ends by itself at the first presence after the wake time.
- **Give lamps back to automatic** (`circadian_layers.reset_manual`): for some
  areas or for every room.
- **Set the scene** (`circadian_layers.set_scene`): puts the rooms of several
  areas in one scene at once, for example `cinema` for the living room and the
  dining table together. `normal` returns to the usual behaviour.
- **Leave lamps to the user** (`circadian_layers.set_manual`): puts lamps (or
  only their brightness or their colour) under manual control, as if changed by
  hand, or gives them back to automatic with **Manual** off.
- **Recalibrate the lamps** (`circadian_layers.recalibrate`): measures what
  each lamp of the rooms adds to the room's own light sensor. Every lamp goes
  off, then each one alone goes to full output for a moment, and they are put
  back as they were. Best done after dark. Daylight compensation can then start
  at once. With **Forget**, the rooms forget what they learned instead.

When a lamp comes under manual control, Home Assistant fires the
`circadian_layers_manual_control` event, with `entity_id`, `room`, `area_id` and
`parts` (brightness, color), for automations.

**Bedtime that changes every day.** Bedtime drives the evening (light lowered
during the 3 hours before it) and the start of the night. In the household
settings, **Bedtime from an entity** takes an `input_datetime` or a time sensor
(for example a prayer time plus 30 minutes, or a phone alarm): while it gives a
time, it replaces the fixed bedtime, and the **Circadian phase** sensor shows
the bedtime in use. The **Start bedtime** service is different: it does not
move bedtime, it switches sleep mode on (night everywhere) now or at the given
time, for one night.

### Daylight compensation

Off by default. In **Configure > Daylight compensation (closed loop)**, turn it
on for the household and set the **cloud delay** (5 min by default). A room can
turn it on or off for itself in its settings (empty: the household setting).

When it is on, the lamps of a lit room only make up what daylight does not
bring: they go up as soon as daylight drops, and go down only once daylight has
stayed higher for the cloud delay, so a passing cloud does not make them pump.
While the room is lit they never go below 10 % of the target. Night, the
cinema, cleaning and sleep scenes are not compensated.

It uses only the room's **own** light sensor. A sensor borrowed from another
room, or the fallback chain, still only decides when to switch on.

Before it starts, the room learns what each of its lamps adds to the sensor.
Once the sky is dark, every stable reading (lamps unchanged for 90 seconds) is
a sample; compensation starts after 3 readings with different lamp outputs,
usually after a few evenings, or at once with the
**Recalibrate the lamps** service. The room's diagnostic sensor shows
`daylight_compensation` (off, no_own_sensor, learning or active),
`daylight_lux` (the daylight the lamps leave out) and, for each lamp,
`sensor_lux_per_1000_lm`.

### Zigbee networks and groups

A command to a Zigbee **group** (Zigbee2MQTT, deCONZ) is a broadcast: it
travels the whole network, and the Zigbee coordinator only keeps a few
broadcasts in flight, for several seconds each. Too many at once (several
groups adapted in the same second, brightness and colour sent together) and the
coordinator drops some: Zigbee2MQTT then logs `dataRequestExt` errors and lamps
miss a step.

Circadian Layers paces its commands:

- groups are recognised by their member list (`group_entities`, `entity_id`)
  or their device model ("Group" in Zigbee2MQTT); the lamp option **Group of
  lamps** forces the choice either way;
- a group gets brightness, then colour once half the transition is over, and
  only the property that changed visibly (5/255 in brightness, 100 K in
  colour);
- every command of the household goes through one queue: at least 300 ms
  between two commands, at most 4 group commands per 10 seconds, switching on
  and off first;
- the gradual adaptation of each room is shifted by a fixed offset (0 to 45 s),
  so rooms do not send in the same second; a lamp still in its transition gets
  nothing new, unless the decision changes (switching on or off, scene, sleep
  mode).

Settings, in **Configure > Commands to the lamps**: adaptation transition
(30 s; 30 to 45 s suit groups), extra delay between brightness and colour
(0 ms), minimal interval between two commands (300 ms) and group commands per
10 seconds (4). If errors remain, lengthen the transition, lower the group
budget, or drive the bulbs one by one instead of the group (each command then
reaches one lamp, without broadcast). The integration diagnostics (**Download
diagnostics**) show the commands sent, held back, replaced and refused, and the
largest burst within 10 seconds.

Two more settings there: **Complete switch-on commands** (on by default, see
Light control) and **Detect changes made outside Home Assistant** (on by
default). Turn the second off if a lamp reports values on its own and is wrongly
taken for manual control. The diagnostics also list each lamp: what it reports,
what it was last asked for, and whether it is manual or adopted.

## Default values

Average horizontal illuminance, in lux.

| Room | Day | Evening | Night |
|---|---|---|---|
| Hallway or landing | 100 | 40 | 3 |
| Stairs | 100 | 60 | 5 |
| Living room | 150 | 60 | 3 |
| Kitchen | 300 | 100 | 5 |
| Bedroom | 100 | 25 | 1 |
| Office | 300 | 150 | off |
| Bathroom | 200 | 80 | 3 |

## Troubleshooting

The **Decision** sensor gives the reason for the last decision: automation off, motion lighting off,
not allowed now, paused while away, nobody present, no light planned, bright
enough, sun high enough, or light needed. The **missing lumens** sensor shows
when a room's lamps are not powerful enough for its target.

Outdoor rooms add two reasons: daylight outside, and outside the schedule.

Home Assistant restarts keep everything: switches, scenes, lamps under manual
control or adopted, lit rooms, sleep mode and a scheduled bedtime.

**Repairs** (Settings > Repairs) warns when a lamp is also listed in Adaptive
Lighting (both would fight over it), and suggests lights or sensors added to a
room's area that are not configured yet. A suggestion you ignore comes back
only if the list changes. A conflict disappears as soon as you take the lamp
out of Adaptive Lighting, and hidden entities (status LEDs, for example) are
never suggested.

It also flags settings the automations need: a lamp without its output, a
room without an active lamp or without a presence sensor, a light sensor that
does not report lux or never gets near 0 in 24 hours (it needs calibrating), a
light sensor unavailable for more than an hour, a lamp unavailable for more than
24 hours, and a bedtime or wake time entity that no longer exists or gives no time (time entities
get 5 minutes after Home Assistant starts before being reported as missing). Each clears by itself once
fixed; ignore the ones that describe what you want (a room on purpose without
presence sensor, for example).

**Light measured with the lamps off, or lamps on without effect.** When a room
has its own light sensor and the integration has learned what each lamp adds to
it (see *Daylight compensation*), it compares, once the sky is dark, the
measured light with what the lamps should give. If the room is empty, every lamp
reports itself off and the sensor still reads well above the light seen before
(more than 3 times and more than 20 lx, for at least 2 minutes), a lamp of a
group may have missed the switch-off: it is sent again to every lamp of the
room, twice at most, a few minutes apart. If the light stays, Repairs shows
**Light measured with every lamp off**, and nothing more is sent until the room
is lit again. After a switch-on from dark, a rise far below what the lamps
should add shows **Lamp on without measurable effect** (try **Switch on without
transition** on that lamp). Neither check runs in daytime, with a borrowed or
household sensor, while a lamp of the area that the room does not drive is on,
or while a linked room or another room lighting the sensor is lit. The
**Decision** sensor shows `anomaly`, `anomaly_lamps`, `anomaly_details` and
`switch_off_retries`.

**How a lamp without effect is told.** Only at night (sun more than 6° below the
horizon). The reference is the median of the readings taken with every lamp off
over the last 10 minutes: a brief spike of the sensor does not count, a rise
that lasts does. The reading with the lamps on is the median of about one
minute, taken 90 seconds after the switch-on. Repairs shows the notice only
after two switch-ons in a row without effect, with the same lamps; the first one
is only noted in the log (info level) and the diagnostics, and a normal
switch-on clears everything. The notice gives the reference, the reading, the
measured rise and the expected rise: a reference well above the usual level of
the dark room points to the sensor rather than the lamp.

The room setting **Check that lamps have an effect** turns this check on or off.
Left empty, it is on, unless the light sensor belongs to another area than the
room: the lamps then add too little to it for the comparison to be reliable.
Turn it off if the sensor is noisy. The check for light with every lamp off is
not affected.

## References

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 and CIE TN 015:2023 (melanopic EDI).
- IES Lighting Handbook, 10th edition, and EN 12464-1:2021 (illuminance levels).
