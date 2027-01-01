"""Solve grounded-only corrections against frozen iron contacts. Never edit tool stats."""
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def report(observations, catalogue):
    if hashlib.sha256(catalogue).hexdigest() != observations['catalogue_sha256']:
        raise ValueError('Measure again against the current catalogue')
    data = json.loads(catalogue)
    ids = sorted(row['item'] for row in data['weapons'] + data['tools'] if row['model'] != 'ranged')
    digest = hashlib.sha256(('\n'.join(ids) + '\n').encode()).hexdigest()
    if digest != data['reach_normalization']['frozen_melee_roster_sha256'] or sorted(observations['items']) != ids:
        raise ValueError('Incomplete or changed grounded roster')
    reach = {}
    for item in ids:
        hits = observations['items'][item]
        if not hits or any(not (0 < h['reach'] < 10 and h['damage'].is_finite() and h['damage'] > 0) for h in hits):
            raise ValueError(f'Invalid strike for {item}')
        reach[item] = sum(h['reach'] * h['damage'] for h in hits) / sum(h['damage'] for h in hits)
    sword = reach[data['reference']['item']]
    low, high = min(reach.values()), max(reach.values())
    for item, r in sorted(reach.items(), key=lambda pair: pair[1]):
        span = sword - low if r < sword else high - sword
        tier = Decimal(100) if r == sword else 100 + 20 * (sword - r) / span
        yield item, r, tier.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)


def solve(observations, catalogue):
    data = json.loads(catalogue, parse_float=Decimal)
    rows = {r['item']: r for r in data['tools'] + data['weapons']}
    canon = data['armor_canon']
    if canon['toughness'] != 0 or sum(canon['weights'].values()) != 1:
        raise ValueError('Review armor canon')

    def expected(hit, pierce=0):
        # CombatRules.getDamageAfterAbsorb, toughness zero. TCon applies
        # -1 armor per native Pierce level before the strike, never -3/-5.
        total = 0
        for key, weight in canon['weights'].items():
            armor = max(Decimal(0), canon['armor'][key] - pierce)
            defense = min(20, max(armor / 5, armor - hit / 2))
            total += weight * hit * (1 - defense / 25)
        return total

    def base(item):
        hits = observations['items'][item]
        if len({h['damage'] for h in hits}) != 1:
            raise ValueError(f'Review nonuniform phase damage: {item}')
        return hits[0]['damage']

    sword = data['reference']['item']
    # Keep the player's innate 1 point separate from the multiplied tool stat.
    reference = (base(sword) - 1) / rows[sword]['multiplier']
    result = {}
    for item, reach, tier in report(observations, catalogue):
        row = rows[item]
        hit = base(item)
        # Both casting tools expose a TCon damage stat but no held damage/speed
        # attributes. Their measured native player speed is 4, not the stat's 1.
        caster = item in ('additionalweaponry:scepter', 'tinkers_things:amethyst_staff')
        if (hit == 1) != caster:
            raise ValueError(f'Unexpected unarmed baseline: {item}')
        speed = 4 if caster else row['speed']
        tool = reference * row['multiplier'] if caster else hit - 1
        target = 1 + reference * tier / 100 * rows[sword]['speed'] / speed
        pierce = 0
        bypass = Decimal(0)
        if row['model'] in ('pierce', 'legacy_piercing'):
            ns, path = item.split(':')
            definition = json.loads((ROOT / f'kubejs/data/{ns}/tinkering/tool_definitions/{path}.json').read_bytes())
            def levels(node):
                if isinstance(node, dict):
                    if node.get('name') in ('tconstruct:pierce', 'tconstruct:piercing'):
                        yield node['name'], node['level']
                    for value in node.values():
                        yield from levels(value)
                elif isinstance(node, list):
                    for value in node:
                        yield from levels(value)
            (name, level), = levels(definition)
            # The measured primary already includes the +/-0.5 stat per level.
            # Estoc's separate full-cooldown hit retains its original multiplier.
            if name == 'tconstruct:pierce':
                pierce = level
            else:
                bypass = level * row['multiplier']
            low, high = Decimal(0), target
            for _ in range(64):
                mid = (low + high) / 2
                if expected(mid, pierce) + bypass < expected(target):
                    low = mid
                else:
                    high = mid
            target = high
        elif row['model'] not in ('ordinary', 'fixed'):
            raise ValueError(item)
        result[item] = dict(tier=float(tier), reach=round(float(reach), 8), base=float(hit),
                            primary=round(float(target), 8), speed=float(speed),
                            toolDelta=round(float((target - hit) / tool), 9))
    return result


if __name__ == '__main__':
    observations = json.loads((ROOT / 'docs/audits/tcon-grounded-reach.json').read_bytes(),
                              parse_float=Decimal, parse_int=Decimal)
    catalogue = (ROOT / 'docs/audits/tcon-pre-retune.json').read_bytes()
    current = json.loads((ROOT / 'kubejs/config/tcon_edps_catalogue.json').read_bytes())
    frozen = json.loads(catalogue)
    for data in (current, frozen):
        for key in ('status', 'table', 'activation', 'measurements'):
            data['reach_normalization'].pop(key, None)
    if current != frozen:
        raise ValueError('Catalogue drift: remeasure before changing the frozen inputs')
    import sys
    if sys.argv[1:] == ['--json']:
        print(json.dumps(solve(observations, catalogue), indent=2, sort_keys=True))
        sys.exit(0)
    print('item,reach,grounded_tier')
    for item, reach, tier in report(observations, catalogue):
        print(f'{item},{reach:.6f},{tier}')
