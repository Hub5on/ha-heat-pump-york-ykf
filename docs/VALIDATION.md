# Release validation / Walidacja wydania

Source: Johnson Controls YORK YKF monoblock service manual, section 6 (Modbus), [manual](https://www.notice-facile.com/en/manual/2703768/johnson%2Bcontrols%2Bykf-series), [page 232](https://www.manualslib.com/manual/4318446/Johnson-Controls-York-Ykf-Series.html?page=232). Related Midea controller documents are corroboration only, not proof of York firmware compatibility.

## Register review

| Protocol address (zero-based) | Interpretation | Validation |
|---|---|---|
| 0 | Power flags | bit 2 ambiguous in some documents; opt-in after observation; bit 3 not exposed |
| 1 vs 101 | Configured mode vs actual outdoor mode | 1 auto, 2 cool, 3 heat configured; 0 off, 2 cool, 3 heat actual |
| 2, 11, 12 | Packed vs separate zone setpoints | Existing 11/12 retained; compare all against controller |
| 3 | Room target | x2, check 0.5°C step |
| 4 | DHW target | Check limits 207/208 |
| 5, 6 | Functions and curve selection | Masked RMW; preserve other fields |
| 7–9 | Forced operations | No writes; read only |
| 10 | Reserved | No writes |
| 100–146 | Operating data | Compare each against controller/independent measurement; output signals not physical confirmation |
| 200 | Device type | high byte 0x07 required for writes |
| 201–208 | Device temperature limits | Verify byte order and actual min/max |
| 210–211 | Capability bits | Never write; check against installation |
| 143–146 | Energy words | Electrical kWh matched panel (788); thermal unit and reset behavior still to verify |

## Hardware acceptance checklist (not yet executed)

- [ ] Record model, wired and hydraulic firmware, actual Modbus address and gateway settings.
- [ ] With writes disabled compare all sensors against panel, including negative outdoor temperature, missing sensors, water flow, temperatures, compressor frequency, status/output bits.
- [ ] Verify pressure/current/voltage/power scaling and raw counters; capture raw values at two known operating points. Verify DC bus voltage scale independently.
- [ ] Record flags before/after toggling CO and DHW individually on wired controller; do not infer physical valve position from outputs alone.
- [ ] Verify configured vs actual mode while idle, heating, cooling (if installed), DHW priority and defrost.
- [ ] Verify all device bounds and zone byte ordering. Confirm weather curve and automatic mode behavior.
- [ ] Enable control only after the above checks. Test safe in-range changes one at a time; compare panel and readback. Test FC16 support without changing other zone permissions.
- [ ] Verify DHW temperature and on/off only if configured and BIT2 independently confirmed.
- [ ] Test disconnect, timeout, malformed/short response and recovery. Confirm unavailable states and no automatic write replay.
- [ ] Test upgrade, duplicate prevention, options reload, HA restart and integration removal.
- [ ] Check HACS/hassfest/pytest on the exact candidate commit. Do not publish a stable release until hardware and CI acceptance is complete.

No safety limits, service parameters or frost-protection behavior should be overridden by this integration.

Use Settings → Devices & services → York YKF → Download diagnostics to capture raw registers before/after a manual controller change. Diagnostic data excludes the gateway address and config entry metadata; review before sharing.

## Field evidence, 2026-12-09

One YKF installation: CO setpoint and quiet-mode on/off reached the wired panel; HA indication lagged. 12 controller output states agreed in the observed heating snapshot. T5 showed 25 °C with sensor physically disconnected (retain configuration filtering, never reject 25 globally). T1 panel blank while register 110 read 38 °C: no verified capability bit; hide by default, optional raw display. Register 132 not a verified Hz reading; retain raw diagnostics. Electrical counter 788 matched 788 kWh on panel; thermal counter 2783→2784 still lacks independent unit/reset confirmation. CO off/on, modes, ECO, curve, quiet level and DHW writes remain untested. Beta.3 requires new hardware acceptance.
