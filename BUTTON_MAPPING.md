# Button Mapping

Default mappings (implemented in VodaUI input service model):

| Physical control | Default action |
|---|---|
| Power button | Open VodaUI Power Menu |
| Shutter button | Toggle screen off / wake |
| Zoom rocker (+) | Volume up |
| Zoom rocker (-) | Volume down |
| Media View button | Open View (Gallery) |

Notes:
- No shutter long-press dependency.
- Button availability is `unknown` until Linux input events are verified on DSC-T90.
- Remapping/conflict detection/reset are implemented in settings/service logic and tested in CI simulation.
