import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import '../styles/depot3d.css';

const DESKTOP_POS = [
  { x: 0.48, y: 0.66, rx: -14, ry: -24, rz: 6 },
  { x: 0.13, y: 0.86, rx: -16, ry: 28, rz: 16 },
  { x: 0.36, y: 0.90, rx: -12, ry: -20, rz: -10 },
  { x: 0.60, y: 0.88, rx: -14, ry: 24, rz: 12 },
  { x: 0.86, y: 0.86, rx: -16, ry: -30, rz: -14 },
  { x: 0.25, y: 0.68, rx: -14, ry: 30, rz: -12 },
  { x: 0.73, y: 0.68, rx: -14, ry: -26, rz: 16 },
];

const PHONE_POS = [
  { x: 0.50, y: 0.64, rx: -14, ry: -22, rz: 6 },
  { x: 0.17, y: 0.91, rx: -16, ry: 24, rz: 14 },
  { x: 0.50, y: 0.93, rx: -12, ry: -18, rz: -8 },
  { x: 0.84, y: 0.90, rx: -14, ry: 22, rz: 10 },
  { x: 0.20, y: 0.77, rx: -16, ry: -26, rz: -12 },
  { x: 0.52, y: 0.79, rx: -14, ry: 26, rz: -10 },
  { x: 0.82, y: 0.76, rx: -14, ry: -24, rz: 14 },
];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function ContainerDepot3D({ overview, onNavigate }) {
  const stageRef = useRef(null);
  const [stageSize, setStageSize] = useState({ w: 1200, h: 660 });
  const [heldId, setHeldId] = useState(null);
  const [openId, setOpenId] = useState(null);
  const [claw, setClaw] = useState({ xPct: 50, rodH: 48, open: true, armSpan: 120 });

  const busyRef = useRef(false);
  const queuedIdRef = useRef(null);
  const activeHeldRef = useRef(null);

  const reducedMotion = useMemo(
    () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches,
    []
  );

  // Build 7 operational Coal Supply Chain containers wired directly to live database metrics
  const containers = useMemo(() => {
    const kpis = overview?.kpis || {};
    const status = overview?.supply_status || {};
    const impact = overview?.organizational_impact || {};
    const clim = overview?.climate_snapshot || {};
    const topAlert = overview?.top_alerts?.[0];

    return [
      {
        id: 'overview',
        navPage: 'overview',
        color: '#D98B36',
        dark: '#9A5E1B',
        line1: 'CONTROL',
        line2: 'TOWER',
        tag: 'UNIT 01',
        kicker: '01 / OPERATIONS OVERVIEW',
        titlePre: 'Live Coal ',
        titleEm: 'Network.',
        body: `${kpis.total_mines ?? 9} mines & ${kpis.total_ports ?? 8} ports supplying ${kpis.total_plants ?? 14} thermal stations. Total stock: ${((kpis.total_inventory_tonnes ?? 0) / 1e6).toFixed(2)} Mt (${kpis.avg_plant_inventory_days ?? '-'} days avg cover).`,
        chips: [`${kpis.total_routes ?? 22} Corridors`, `${Math.round((kpis.total_daily_movement_tonnes ?? 0) / 1000)}k t/day`, `${kpis.at_risk_routes_count ?? 0} At-Risk Routes`],
        cta: 'Open Operations Overview →',
      },
      {
        id: 'map',
        navPage: 'map',
        color: '#1D55D8',
        dark: '#123A9C',
        line1: 'SUPPLY',
        line2: 'MAP',
        tag: 'UNIT 02',
        kicker: '02 / GEOSPATIAL LOGISTICS',
        titlePre: 'Zero-API ',
        titleEm: 'Corridors.',
        body: `Interactive India vector + Leaflet network tracing Mine → Siding → Rail Trunk → Thermal Plant paths with instant click-to-inspect risk drawers.`,
        chips: ['Canvas 60fps', '36 ML Segments', 'Multi-Criteria Filters'],
        cta: 'Launch Supply Chain Map →',
      },
      {
        id: 'risk',
        navPage: 'risk',
        color: '#E5322D',
        dark: '#A91F1B',
        line1: 'CRITICAL',
        line2: 'ALERTS',
        tag: 'UNIT 03',
        kicker: '03 / DISRUPTION EXPOSURE',
        titlePre: 'Immediate ',
        titleEm: 'Bottlenecks.',
        body: topAlert ? `${topAlert.title} at ${topAlert.location}. ${status.critical_inventory_plants ?? 0} plants below critical safety buffer.` : 'Real-time 6-dimension risk scoring across all rail, port, and mine corridors.',
        chips: [`${Math.round((kpis.disruption_exposure_tonnes_per_day ?? 0) / 1000)}k t/d Exposed`, 'TreeSHAP ML', '6-Factor Weights'],
        cta: 'Inspect Risk Engine →',
      },
      {
        id: 'origins',
        navPage: 'origins',
        color: '#46B783',
        dark: '#2A7D56',
        line1: 'COAL',
        line2: 'ORIGINS',
        tag: 'UNIT 04',
        kicker: '04 / MINES & IMPORT TERMINALS',
        titlePre: 'Sourcing & ',
        titleEm: 'Dependencies.',
        body: `Tracks major Indian coalfields (Korba, Talcher, Singrauli, Wardha, Godavari, Jharia) alongside 8 East/West Coast coal import ports.`,
        chips: ['9 Coalfields', '8 Coastal Ports', 'Concentration %'],
        cta: 'Explore Coal Origins →',
      },
      {
        id: 'plants',
        navPage: 'plants',
        color: '#F6B919',
        dark: '#C08A0A',
        line1: 'POWER',
        line2: 'PLANTS',
        tag: 'UNIT 05',
        kicker: '05 / THERMAL FLEET INTELLIGENCE',
        titlePre: 'Stock ',
        titleEm: 'Resilience.',
        body: `Monitors ${((impact.total_monitored_mw ?? 0)).toLocaleString()} MW thermal generation. Calculates live inventory days, daily burn gaps, and alternate sourcing.`,
        chips: [`${status.critical_inventory_plants ?? 0} Critical (<3d)`, `${status.high_risk_inventory_plants ?? 0} High Risk`, '14-Day Forecast'],
        cta: 'Open Plant Intelligence →',
      },
      {
        id: 'climate',
        navPage: 'climate',
        color: '#97A1AD',
        dark: '#6C7682',
        line1: 'CLIMATE',
        line2: 'HORIZON',
        tag: 'UNIT 06',
        kicker: '06 / ENSO · IOD TELECONNECTIONS',
        titlePre: 'Seasonal ',
        titleEm: 'Early Warning.',
        body: `Active ${clim.enso_phase ?? 'La Niña'} signal (ONI ${clim.oni_enso_index?.toFixed(2) ?? '-0.75'}, IOD ${clim.iod_dmi_index?.toFixed(2) ?? '+0.42'}) feeding 1–6 month hazard & XGBoost corridor models.`,
        chips: ['1–6M Outlook', 'Flood & Heat Exposure', 'What-If Stress Lab'],
        cta: 'Open Climate & Simulator →',
      },
      {
        id: 'impact',
        navPage: 'reports',
        color: '#2546B8',
        dark: '#172F80',
        line1: 'COMPANY',
        line2: 'IMPACT',
        tag: 'UNIT 07',
        kicker: '07 / ORGANIZATIONAL VALUE & ROI',
        titlePre: 'Why Utilities ',
        titleEm: 'Deploy RailENSO.',
        body: `Replaces 24h reactive weather alerts with 1–6 month planning. Protects ${((impact.at_risk_generation_mw ?? 0)).toLocaleString()} MW exposed capacity using ${Math.round((impact.available_reroute_spare_tpd ?? 0) / 1000)}k t/d spare rerouting capacity.`,
        chips: ['Avoid Forced Outages', 'Cut Rake Delays', 'CSV & PDF Reports'],
        cta: 'Generate Executive Reports →',
      },
    ];
  }, [overview]);

  // Recalculate stage dimensions on resize
  useEffect(() => {
    const updateSize = () => {
      if (!stageRef.current) return;
      const rect = stageRef.current.getBoundingClientRect();
      setStageSize({ w: rect.width, h: rect.height });
    };
    updateSize();
    window.addEventListener('resize', updateSize);
    return () => window.removeEventListener('resize', updateSize);
  }, []);

  const isPhone = stageSize.w <= 700;
  const baseW = isPhone ? Math.min(170, Math.max(125, stageSize.w * 0.38)) : Math.min(285, Math.max(195, stageSize.w * 0.195));
  const baseH = isPhone ? baseW * 0.6 : baseW * 0.43;
  const baseD = isPhone ? baseW * 0.56 : baseW * 0.4;
  const growth = isPhone ? 2.25 : 1.92;
  const topCenterY = isPhone ? 0.34 : 0.33;

  const pickSequence = useCallback(async (targetId) => {
    if (busyRef.current) {
      queuedIdRef.current = targetId;
      return;
    }
    if (activeHeldRef.current === targetId) return;

    busyRef.current = true;
    const t = reducedMotion ? 0 : 1;
    const targetIdx = containers.findIndex((c) => c.id === targetId);
    if (targetIdx === -1) {
      busyRef.current = false;
      return;
    }
    const posList = isPhone ? PHONE_POS : DESKTOP_POS;
    const targetPos = posList[targetIdx];

    // Step 1: Close doors & return currently held container to pile
    if (activeHeldRef.current) {
      setOpenId(null);
      await sleep(450 * t);
      const prevIdx = containers.findIndex((c) => c.id === activeHeldRef.current);
      const prevPos = posList[prevIdx];
      setClaw({
        xPct: prevPos.x * 100,
        rodH: Math.max(48, prevPos.y * stageSize.h - 110),
        open: false,
        armSpan: (baseW * 1.06) / 2,
      });
      activeHeldRef.current = null;
      setHeldId(null);
      await sleep(850 * t);
      setClaw((c) => ({ ...c, open: true, rodH: 48 }));
      await sleep(220 * t);
    }

    // Step 2: Travel along overhead rail above chosen container with fingers open
    setClaw({
      xPct: targetPos.x * 100,
      rodH: 48,
      open: true,
      armSpan: (baseW * 1.06) / 2,
    });
    await sleep(750 * t);

    // Step 3: Drop down onto container
    setClaw({
      xPct: targetPos.x * 100,
      rodH: Math.max(60, targetPos.y * stageSize.h - 108),
      open: true,
      armSpan: (baseW * 1.06) / 2,
    });
    await sleep(560 * t);

    // Step 4: Close fingers & grip
    setClaw((c) => ({ ...c, open: false }));
    await sleep(240 * t);

    // Step 5: Lift to top centre, straighten tilt, grow real @property width/height/depth
    activeHeldRef.current = targetId;
    setHeldId(targetId);
    setClaw({
      xPct: 50,
      rodH: Math.max(36, topCenterY * stageSize.h - (baseH * growth) / 2 - 64),
      open: false,
      armSpan: (baseW * growth * 1.06) / 2,
    });
    await sleep(950 * t);

    // Step 6: Swing doors open -122 / +122 deg
    setOpenId(targetId);
    await sleep(750 * t);

    busyRef.current = false;
    if (queuedIdRef.current && queuedIdRef.current !== activeHeldRef.current) {
      const nextId = queuedIdRef.current;
      queuedIdRef.current = null;
      pickSequence(nextId);
    } else {
      queuedIdRef.current = null;
    }
  }, [baseH, baseW, containers, growth, isPhone, reducedMotion, stageSize.h, topCenterY]);

  // Auto-pick first operational unit 0.5s after mount & handle Escape key
  useEffect(() => {
    const timer = setTimeout(() => {
      pickSequence('overview');
    }, 500);
    const onKeyDown = (e) => {
      if (e.key === 'Escape') pickSequence('overview');
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      clearTimeout(timer);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, []);

  const posList = isPhone ? PHONE_POS : DESKTOP_POS;

  return (
    <div className="depot-stage" ref={stageRef}>
      <div className="depot-grid" aria-hidden="true" />
      <div className="depot-backdrop-word" aria-hidden="true">RAILENSO</div>

      <div className="depot-telemetry-tag">
        RAILENSO DEPOT · <span>7 FREIGHT UNITS</span> · LIVE COAL NETWORK
      </div>

      {/* Quick Nav Buttons on Stage */}
      <div className="depot-quick-nav">
        {containers.slice(0, 5).map((c) => (
          <button
            key={c.id}
            className={`depot-nav-btn ${heldId === c.id ? 'active' : ''}`}
            onClick={() => pickSequence(c.id)}
          >
            {c.line1} {c.line2}
          </button>
        ))}
      </div>

      {/* Overhead Rail & White Robot Claw */}
      <div className="depot-rail" aria-hidden="true" />
      <div className="claw-carriage" style={{ left: `${claw.xPct}%` }} aria-hidden="true">
        <span className="claw-wheel" />
        <span className="claw-wheel" />
        <div className="claw-rod" style={{ height: `${claw.rodH}px` }}>
          <div className={`claw-grip-head ${claw.open ? 'open' : ''}`} style={{ '--arm-span': `${claw.armSpan}px` }}>
            <div className="claw-finger left" />
            <div className="claw-finger right" />
          </div>
        </div>
      </div>

      {/* 7 3D Containers */}
      {containers.map((c, idx) => {
        const isHeld = heldId === c.id;
        const isOpen = openId === c.id;
        const pos = posList[idx];
        const w = isHeld ? baseW * growth : baseW;
        const h = isHeld ? baseH * growth : baseH;
        const d = isHeld ? baseD * growth : baseD;
        const leftPct = isHeld ? 50 : pos.x * 100;
        const topPct = isHeld ? topCenterY * 100 : pos.y * 100;
        const rx = isHeld ? -7 : pos.rx;
        const ry = isHeld ? -11 : pos.ry;
        const rz = isHeld ? 0 : pos.rz;
        const zIndex = isHeld ? 40 : Math.round(pos.y * 15) + 3;

        return (
          <div
            key={c.id}
            className={`container-3d-wrap ${isHeld ? 'held' : 'in-pile'} ${isOpen ? 'doors-open' : ''}`}
            style={{
              left: `${leftPct}%`,
              top: `${topPct}%`,
              zIndex,
              '--cw': `${w}px`,
              '--ch': `${h}px`,
              '--cd': `${d}px`,
              '--rx': `${rx}deg`,
              '--ry': `${ry}deg`,
              '--rz': `${rz}deg`,
            }}
          >
            <div className="container-3d-box">
              {/* Back interior wall holding live intelligence content */}
              <div className="c-face c-back">
                <div className="c-interior-content" aria-hidden={!isOpen}>
                  <div className="c-int-kicker" style={{ color: c.color }}>{c.kicker}</div>
                  <h3 className="c-int-heading">
                    {c.titlePre}<em style={{ color: c.color }}>{c.titleEm}</em>
                  </h3>
                  <div className="c-int-body">{c.body}</div>
                  <div className="c-int-chips">
                    {c.chips.map((ch) => (
                      <span key={ch} className="c-int-chip">{ch}</span>
                    ))}
                  </div>
                  <button
                    className="c-int-cta"
                    style={{ background: c.color }}
                    tabIndex={isOpen ? 0 : -1}
                    onClick={(e) => {
                      e.stopPropagation();
                      onNavigate(c.navPage);
                    }}
                  >
                    {c.cta}
                  </button>
                </div>
              </div>

              {/* Other 4 structural faces */}
              <div className="c-face c-top c-ribs" style={{ backgroundColor: c.color }} />
              <div className="c-face c-bottom c-ribs" style={{ backgroundColor: c.dark }} />
              <div className="c-face c-left" style={{ backgroundColor: c.dark }} />
              <div className="c-face c-right" style={{ backgroundColor: c.dark }} />

              {/* Front clickable doors */}
              <div className="c-front-plane">
                <button
                  className="c-door-btn"
                  aria-label={`Inspect ${c.line1} ${c.line2}: ${c.kicker}`}
                  onClick={() => pickSequence(c.id)}
                >
                  <div className="c-door left c-ribs" style={{ backgroundColor: c.color }}>
                    <div className="c-door-inner" />
                  </div>
                  <div className="c-door right c-ribs" style={{ backgroundColor: c.color }}>
                    <div className="c-door-inner" />
                  </div>
                  <div className="c-front-label">
                    {c.line1}<br />{c.line2}
                  </div>
                  <div className="c-front-tag">{c.tag}</div>
                </button>
              </div>
            </div>
          </div>
        );
      })}

      <div className="depot-pick-pill">PICK A FREIGHT UNIT ↓</div>
    </div>
  );
}
