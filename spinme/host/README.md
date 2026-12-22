# spinme host library + unit tests

| Dir | Contents |
|-----|----------|
| `event/` | TaskEvent envelope/bodies, Draw/Net/Sched event APIs |
| `shape/` | Shapes, glass draw pipeline, glyphs, pack66, chrome |
| `actor/` | Registry, boot, controllers, Net/Log/KV, Test |
| `base/` | Queue, KV store, init, runtime_cfg, ISR mail, sync |
| `../tests/<subject>/c/` | PC unit + golden tests (`make test`), by subject |
| `../tests/ui/py/` | Python UI demos via `build/test_driver` |
| `../tests/ondevice/` | Post-flash/OTA: `POST /event/test/testrun` (path is lowercased) |

See `../tests/README.md`.

```bash
make test
../tests/ondevice/run_test.sh smoke   # needs SPINME_HOST / board
```
