#!/usr/bin/env python3
from _common import *

def main():
    ap = argparse.ArgumentParser(description='Return tiny mission-control snapshot. No broad market data.')
    ap.add_argument('--mission-file', default='mission_control.json')
    ap.add_argument('--positions-file', default='state/open_positions.json')
    ap.add_argument('--watchlist-file', default='state/watchlist.json')
    ap.add_argument('--hypotheses-file', default='state/active_hypotheses.json')
    ap.add_argument('--risk-limits-file', default='state/risk_limits.json')
    ap.add_argument('--emergency-stop-file', default='state/emergency_stop')
    args = ap.parse_args()
    req = vars(args)
    try:
        mission = load_json(args.mission_file, {}) or {}
        positions = ensure_list(load_json(args.positions_file, []))
        watchlist = ensure_list(load_json(args.watchlist_file, []))
        hypotheses = ensure_list(load_json(args.hypotheses_file, []))
        risk_limits = load_json(args.risk_limits_file, {}) or {}
        stop_path = Path(args.emergency_stop_file)
        if not stop_path.is_absolute(): stop_path = ROOT / stop_path
        risk_flags = [p for p in positions if p.get('risk_flag') or p.get('status') in ('at_risk','oor','near_edge')]
        data = {
            'mission': mission,
            'counts': {
                'open_positions': len(positions),
                'positions_with_risk_flags': len(risk_flags),
                'watchlist_items': len(watchlist),
                'active_hypotheses': len(hypotheses)
            },
            'emergency_stop': stop_path.exists(),
            'mode': mission.get('mode'),
            'risk_limits_keys': sorted((risk_limits.get('limits') or {}).keys()) if isinstance(risk_limits, dict) else [],
            'next_instruction': 'Choose the next helper and parameters. Do not load broad data.'
        }
        emit(True, 'mission_control', req, data)
    except Exception as e:
        emit(False, 'mission_control', req, error=str(e))
        raise SystemExit(1)
if __name__ == '__main__': main()
