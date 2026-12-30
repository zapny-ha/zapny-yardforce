<p align="center">
  <img src="custom_components/zapny_yardforce/brand/icon@2x.png" width="128" alt="Zapny Yardforce">
</p>

<h1 align="center">Zapny Yardforce</h1>

<p align="center">
  English · <a href="https://github.com/zapny-ha/zapny-yardforce/blob/main/README.sk.md">Slovensky</a> · <a href="https://zapny.eu">zapny.eu</a>
</p>

<p align="center">
  <a href="https://hacs.xyz"><img src="https://img.shields.io/badge/HACS-Custom-orange.svg" alt="HACS Custom"></a>
  <img src="https://img.shields.io/github/v/release/zapny-ha/zapny-yardforce" alt="Release">
</p>

---

**Zapny Yardforce** connects Yard Force robotic mowers that use the MOWAP app to Home Assistant,
through the MOWAP cloud or directly over WiFi. It is part of the [Zapny](https://zapny.eu)
family: small, dependable add-ons for Home Assistant.

> [!WARNING]
> Early version. Testing on a real mower has only begun. A real X50i was added through the cloud.
> Commands and the schedule are not confirmed on it yet. The protocol comes from static
> analysis of MOWAP 1.5.2.

This is an unofficial integration. It is not affiliated with Yard Force or MOWAP.

## Models

| Model | Control through this integration |
| --- | --- |
| X50i | Added and read on a real mower |
| X60i, X80i, X100i | Not tried. They share a manual with the X50i. |
| AMIRO 350i, AMIRO 400i | Not tried. Their manual names the MOWAP app too. |

You choose the model when you add the mower. If the cloud names a model from this list, it
is already filled in. To change it later, open the integration's options. The model names
the mower and tells the [Zapny Yardforce Mower Card][card] which mower to draw. It has no effect on the
commands. Mowers added before 0.7.0 are an X50i.

[card]: https://github.com/zapny-ha/zapny-yardforce-mower-card

## Connection

| | Through the MOWAP cloud | Directly |
| --- | --- | --- |
| Works when | the mower is on the home WiFi and works in the app over mobile data | Home Assistant reaches the mower on TCP port 8088 |
| Needs | a MOWAP account with an email or phone number and a password | the mower's address |

MOWAP uses the direct connection only on the mower's own hotspot, at `11.11.11.254`. The
first test on a home network found port 8088 closed, so start with the cloud.

About the cloud:

- **Use a password you have nowhere else.** The manufacturer's cloud offers no encryption.
  The app sends the name and an MD5 hash of the password in the clear, and so does this
  integration. Home Assistant stores the hash, not the password.
- Signing in may log the MOWAP app out on your phone. The integration signs in only when
  you add the mower or change the account.
- To keep the app and Home Assistant apart, create a second MOWAP account, share the mower
  with it (**Share device** in the app, then scan the code with the second account) and use
  that account in Home Assistant.
- Accounts that sign in with Google, Facebook or Twitter are not supported. Use a second
  account for them too.

To check a direct connection from a computer with Python 3.13, use a copy of this
repository. This only reads values and prints all traffic:

```sh
python tools/probe.py 192.168.1.50  # mower's address on the home network
python tools/probe.py               # connected to the mower's hotspot
```

## Installation

1. In HACS, open the menu, choose **Custom repositories** and add
   `https://github.com/zapny-ha/zapny-yardforce` as an **Integration**.
2. Download **Zapny Yardforce** and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration**, choose **Zapny Yardforce**,
   pick the connection and then the model.

**Updating from 0.8.0 or older:** the integration has a new internal name, `zapny_yardforce`,
since 0.9.0. Home Assistant treats it as a new integration, so the mower has to be added
again and the schedule set again.

1. Write down the times of the schedule and the integration's options.
2. In **Settings > Devices & services**, delete the mower's old entry.
3. Update the integration in HACS and restart Home Assistant.
4. Add **Zapny Yardforce** again, as in step 3 above, then set the options and the schedule.
5. Check the entity IDs in your cards and automations. If you use the schedule card, change
   its `type` to `custom:zapny-yardforce-schedule-card`.
6. If the folder `custom_components/yardforce_x50i` is still there, delete it.

Requires Home Assistant 2026.2 or newer. The integration icon is shown from 2026.3.

## Entities

| Entity | Content |
| --- | --- |
| Lawn mower | Activity, with start, pause and dock. Works with the standard mower cards and actions. |
| Battery | Charge in percent |
| Charging | Whether the mower is charging |
| State | Detailed state, such as lifted, trapped or outside mowing hours |
| Mowing schedule | Switch that turns the schedule in Home Assistant on and off, for example from a weather automation |
| Skip next mowing | Switch that leaves out the next scheduled start and then turns itself off |
| Rain | Dry, raining or grass drying, with the time when it will be dry. Exists when a rain sensor or weather is chosen. |
| Next scheduled mowing | When the schedule starts the mower next |
| Ultrasonic sensor, Ultrasonic sensor distance | Settings stored in the mower |
| Edge cutting | Setting stored in the mower (*Trimming* in the app) |
| Edge width | Setting stored in the mower (*Width* under *Boundary set* in the app). |
| Boundary signal | *Signal* in the app, S1 or S2. It has to match the charging station, otherwise the mower may not recognize the boundary wire. |
| Rain sensor, Delay after rain | Settings stored in the mower |
| Synchronize clock | Sets the mower's date and time to those of Home Assistant |
| Last fault | The last fault the mower announced. It stays after the fault is gone. |

The settings show what the mower reports and are read again every 10 minutes. A setting
the mower does not answer for gets no entity.

## Mowing schedule

Administrators find **Mowing** (**Kosenie** in Slovak) in the sidebar. Set the times for
each day there and turn the schedule on. It is off after installation.

<img src="docs/screenshots/panel.png" alt="The schedule panel in the light and the dark theme" width="700">

- The same schedule is available as a dashboard card. Edit a dashboard, choose **Add card**
  and look for **Zapny Yardforce Schedule Card**. Only administrators can change the
  times, other users see them.
- Home Assistant starts the mower at the beginning of each time and sends it back at the
  end. Runs you start yourself outside these times are left alone.
- The panel and the card show whether the next start will run on time or what holds it, and
  why the last one did not happen. **Skip it** leaves out only that start and can be taken
  back until then. If mowing is waiting, for example for dry grass, that one is skipped.
- To make the schedule wait for dry grass, open the integration's options (the gear in
  **Settings → Devices & services → Zapny Yardforce**) and choose a rain sensor, a weather
  entity or both, and how long the grass dries. When it is wet, a start waits and a
  scheduled run is sent back. Mowing begins or goes on when it dries at least 15 minutes
  before the end of the scheduled time. A start in Home Assistant works in any weather. An
  unavailable entity counts as dry. The panel and the card always show what the chosen
  entities report, also while the schedule is off.
- A start is skipped when the mower reports a problem or cannot be started within
  5 minutes, so it does not set off when somebody switches it on later.
- Nothing is started while Home Assistant is not running, and a missed start is not made up
  for. A due return is, for up to an hour.
- The mower can store a schedule of its own, which may start it at other times. The panel
  shows it. Turn off all mowing days in the MOWAP app to avoid this.

Two things are still to be confirmed on a real mower: that it starts on command while its
own schedule is off, and whether it goes on mowing after recharging within a scheduled
time.

The switches and bars use the Zapny amber. To change it, set `zapny-theme-accent` in your
theme, for example `zapny-theme-accent: "#4caf50"`.

## Safety

Starting the mower spins up the blades. Guard automations with conditions, and try it for
the first time with the mower in sight.

The integration never sends a factory reset or a firmware update.

## Troubleshooting

Enable debug logging on the integration page to record all traffic with the mower. The log
contains the mower's MAC address, but neither the password nor its hash.

### Why there is no local control yet (beta)

A mower connected through the cloud can also be tried on the home network, to find out why
direct control does not work there. In the integration's options, enter the **Mower's
address at home**. Leave the field empty to turn this off.

- Home Assistant then tries ports 8088 and 5000 every 5 minutes and after each change the
  cloud reports. It listens, asks for the state and writes down everything it hears. It
  never sends a command that moves the mower or changes a setting.
- The entities still use only the cloud. A failed attempt does not affect them.
- To get the log, open **Settings > Devices & services > Zapny Yardforce**, then ⋮ next to
  the mower and **Download diagnostics**. The same text is in the configuration folder in
  `zapny_yardforce_local_<MAC>.log`. It contains the mower's IP and MAC address, but nothing
  about the account. It holds at most about 1 MB and is deleted together with the mower.

## Support

- Bugs and ideas: [Issues](https://github.com/zapny-ha/zapny-yardforce/issues)
- Please include your Home Assistant version, the integration's version and a log
  (**Settings > System > Logs**).
- Docs and news: [zapny.eu](https://zapny.eu)

## Development

```sh
uv run pytest
uv run ruff check .
```

The tests run the integration in Home Assistant against a simulated mower. They check it
against the analysis, not against real hardware. The protocol library in
`custom_components/zapny_yardforce/mowap` does not depend on Home Assistant.

The images in `custom_components/zapny_yardforce/brand` are rendered from the SVG files in
`assets`. They belong to the Zapny brand and are not official Yard Force artwork.

Parts are adapted from [cloudhawk-mower](https://github.com/nathanmarlor/cloudhawk-mower)
(MIT), see
[THIRD_PARTY_NOTICES.md](custom_components/zapny_yardforce/THIRD_PARTY_NOTICES.md).

## License

[MIT](LICENSE)

---

<sub>Zapny is an independent project and is not affiliated with Home Assistant, Nabu Casa, Yard Force or MOWAP.</sub>
