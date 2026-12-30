"""Source/config estimates, not a loaded grid, survival route or multiplayer receipt."""
import json
import math
from pathlib import Path
import tomllib
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'kubejs/data'


def config(path):
    return tomllib.loads((ROOT / path).read_text())


def fitted(path):
    return json.loads((DATA / path).read_text())['recipes'][0]['recipe']


class WorkshopPower(unittest.TestCase):
    def test_equal_press_load(self):
        machines = config('defaultconfigs/compressedcreativity-server.toml')['machines']
        compressor = machines['rotational_compressor']
        motor = machines['compressed_air_engine']
        grid = config('defaultconfigs/powergrid-server.toml')
        pncr = config('config/pneumaticcraft-common.toml')['Machine Properties']
        self.assertEqual(pncr['flux_compressor_efficiency'], 20)
        self.assertEqual(motor['air_usage_idle'], 0)
        self.assertEqual(motor['work_pressure'], 3)
        press = config('defaultconfigs/create-server.toml')['kinetics']['stressValues']['v2']['impact']['mechanical_press']
        self.assertEqual(motor['stress'], press * 128)
        # 128 RPM direct press, neutral fitted materials. No utility overhead.
        ml = motor['air_usage_work']
        compressors = ml / (2 * compressor['base_production'])
        self.assertEqual(compressors, 2)
        direct = compressors * compressor['stress']
        self.assertEqual(motor['stress'] / direct, .25)
        torque = grid['kinetics']['torqueForStress']
        watts = torque * (math.pi / 30) ** 2
        fe = grid['electricity']['forgeEnergyPerWatt'] * watts
        motor_su_per_watt = .87 * 30 * math.pi / torque
        self.assertLess(watts * motor_su_per_watt, .90)
        self.assertLess(pncr['pneumatic_dynamo_efficiency'] / 100, 216)
        for generation in (1, .92, .8, .5):
            electric = motor['stress'] / (motor_su_per_watt * generation * watts)
            self.assertLess(electric, direct)
            for cooling in (1, .75, .5):
                flux = ml * 216 / (fe * generation * cooling)
                self.assertGreater(flux, direct)
            print(f'Generator {generation:.0%}: {electric:.0f} SU electric, {direct:.0f} SU air, '
                  f'{ml * 216 / (fe * generation):.0f} SU via cold Flux Compressor')
        # A single full tank discharging from 4 bar to the 2.8 bar running cutoff.
        burst = motor['volume'] * (4 - (motor['work_pressure'] - .2)) / ml
        self.assertAlmostEqual(burst, 30)
        for n in (1, 10):
            # Compare one eight-block drop per station. Generator/winding and
            # chamber fixed costs are site-specific and are not counted here.
            tubes = fitted('pneumaticcraft/recipes/pressure_tube.json')['result']['count']
            batches = math.ceil((8 + 1 + compressors) * n / tubes)
            print(f'{n} presses: {n} air engines + {int(n * compressors)} compressors + '
                  f'{batches} tube batches, {n * ml:g} mL/t sustained; '
                  f'{n} electric motors: {6*n} coils (PowerGrid recipe: {24*n} wires), '
                  f'{4*n} magnets, {n} precision mechanisms')

    def test_voltage_and_distance(self):
        # Straight two-conductor run, specified receiving voltage; terminals,
        # sag, integer segment rounding and transformer losses not simulated.
        pin = config('mods/power-grid.pw.toml')['filename']
        with ZipFile(ROOT.parent / '.cache/bc/packwiz-downloads/mods' / pin) as jar:
            wire = json.loads(jar.read('data/powergrid/powergrid/wire_types/wire.json'))
        for length in (16, 64, 256, 1024, 2000):
            resistance = 2 * length * wire['itemsPerMeter'] * wire['resistancePerItem']
            losses = []
            for volts in (128, 1024):
                amps = 2048 / volts
                self.assertLess(amps, wire['maximumCurrent'])
                losses.append(amps**2 * resistance)
            self.assertLess(losses[1], losses[0])
            self.assertLess(losses[1], 2048 * .01)
            print(f'{length} blocks: 2048 W delivered, line loss {losses[0]:.2f} W at 128 V, {losses[1]:.2f} W at 1024 V')

    def test_hot_water_freight(self):
        exchange = json.loads((DATA / 'heat_pipes/liquid_coolants/water_to_hot_water.json').read_text())
        self.assertEqual(exchange['cold_fluid'], 'minecraft:water')
        self.assertEqual(exchange['hot_fluid'], 'heat_pipes:hot_water')
        self.assertEqual(exchange['cooling_per_bucket'] / exchange['heat_per_bucket'], .5)
        self.assertGreater(config('config/heat_pipes-common.toml')['pipe_behavior']['pipe_loss_per_tick'], 0)


if __name__ == '__main__':
    unittest.main()
