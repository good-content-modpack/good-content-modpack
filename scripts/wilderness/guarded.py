"""Contested alternatives, not a second placement grid. See templates.py for legend.
Up to four slices above ground; the 2x2 clearing in front is reserved for the resident.
"""
from templates import DATA, LOOT, FloatTag, template

BORN = 'born_in_chaos_v1:'


def wild(species, variant):
    return dict(id='untamedwilds:'+species, Variant=variant, ManEater=True)


# Caption, resident, ground layer, shoulder layer, skyline. Trailing empty rows omitted.
SITES = {
    'bears_larder': [
        ('Split honey tree', wild('bear', 0), '.VLLV. .L3@Lm .h~..S f....j ....e.', '.VLLV. .L..Lh', '..LVV. .V..h.'),
        ('Under the scree', wild('bear', 2), '.ikqkf mk@3qm s..~.S .....m .e..h.', '.mqqk. Sk..mS .....h', '..qkS. .S..h.'),
        ('Raided stores', wild('bear', 0), 'LXXXL. L3@e3j h.~..l .e.... ....1.', 'LXVVL. V...H. .....h', 'VVh.LV .....V'),
    ],
    'predators_cache': [
        ('Red ledge', wild('big_cat', 5), '.inqq. .k@~qk s.1..Q ....1. j.....', '..nqi. .S..ks', '..QQs. ....h.'),
        ('Dragged uphill', wild('big_cat', 2), '..mLXV .m4@.L .S~..h ....e. .1....', '..SLXV .h...V', '...LVV'),
        ('The forked snag', wild('big_cat', 5), 'f7.X7. .7@.LV .h~1.. .....j ....1.', '.78.L. .V..LV', '.7..V. ....VV'),
    ],
    'terror_bird_nest': [
        ('Egg ring', dict(id='untamedwilds:terror_bird', Variant=0), '.DXXD. X3443X .D@.Dj .e..h.', '.OOEO. OJ..JO .E..O.'),
        ('Reed cradle', dict(id='untamedwilds:terror_bird', Variant=2), 'f.XXXf .X343X .@vEX. ....e. j.....', '..OEO. .OJ.JO ....O.'),
    ],
    'feeding_ground': [
        ('Picked clean', BORN+'dread_hound', '.n..n. .k4C4q .@~.1. .....s 1.....', '.Q..Q. .4..4.', '..... .s..s.'),
        ('Red trail', BORN+'dread_hound', '.XXL.. nC4C4n Q.~.@s .1.... ....1.', '..hL.. Q.4..Q', '...h.. ..B...'),
    ],
    'failed_woodcutter': [
        ('Unfinished stack', BORN+'zombie_lumberjack', 'LXXXXL LXXX@l .l~..e j..... .L..L.', 'LXXXhL .XX..h ...... ...... .L..L.', 'LV...h .h.... ...... ...... .L..L.', 'VV.... .VV... .VVV.. .VXVV. .XXXX.'),
        ('Caught in the fall', BORN+'zombie_lumberjack', '.VXXXL .VXL@L l.~.ex .....l .L...L', '.VVXXL .h...L ...... ...... .L...L', '..V..L ...... ...... ...... .L...L', '..V..V ..VV.V ...VVV .VXXVV .XXXXX'),
        ('Sawpit', BORN+'zombie_lumberjack', 'lxxxll .@~.ZZ .x..Zl ....e. l...l.', 'h.xx.l ....Zw ...... ...... l...l.', '.....h ....Z. ...... ...... l...l.', '...... ....O. ..OOO. OODDO. xxxxx.'),
    ],
    'last_stand': [
        ('Broken colours', 'minecraft:zombie', 'DXXD|. D@.OD. O.~..D ....1. .e....', 'E..D|. ..... .....E', '...!|.'),
        ('Barricade', BORN+'decrepit_skeleton', '.LXDLL .D@.GD .E~..E .....1 h|..|.', '.L.ELD .E...E ...... ...... .|..|.', '.L..!. ...... ...... ...... .|..|.', '.X.... .X.... .XEE.. .XGGG. .XXXX.'),
        ('The breach', 'minecraft:zombie', 'mcm.cb b.@.c| S.1~.s .h.... .....j', 'ScS.Bc S...B|', '.B...B ....!|'),
    ],
    'disturbed_cairn': [
        ('Unsealed', BORN+'decrepit_skeleton', '.mccm. Sc@.cS .B~1B. .h..j. .b..b.', '.bcnS. .B..S. ...... ...... .c..c.', '..nQ.. ...... ...... ...... .b..b.', '..B... ..B... ..BS.. .SccS. .BccB.'),
        ('Twin markers', 'goety:rattled', '.n..n. mcmcqm S.@.S. 1...h.', '.n..n. .Sm.Q.', '.Q..Q.'),
        ('Tilted tomb', 'goety:frayed', '...nn. .mncnk S.@.BS .1...f ....h.', '...Qc. .QnnB.', '....B. ..Q...'),
    ],
    'burn_scar': [
        ('Lightning strike', BORN+'bone_imp', '.z676. zQF@Qn .1..~Q .....1 j.....', '.Q67Q. Q....Q', '..67..'),
        ('Cinder oven', BORN+'seared_spirit', '.nnzn. n6zF6n Q.@.Q. .1..1.', '.Qn6Q. Q6..6Q', '..Q6.. .Q..Q.'),
    ],
    'poachers_hide': [
        ('Camouflage screen', 'takesapillage:archer', '7XXX7V 7@K.DV .O..hV ....e.', '7VVV7V |...|h', 'V8VVV. |...|.'),
        ('Snare line', 'takesapillage:skirmisher', '.7XX7. .|w@|L .E..~E f....h .e....', '.7..7. .|..|L', '.7887. .w...V'),
    ],
    'highwaymans_stash': [
        ('Toll bar', 'minecraft:pillager', '7DD7.. |@.D7. E.~.EO .....1 j.....', '7EE7.. |...7.', '7!.7.. ....88'),
        ('Roadside lean-to', 'takesapillage:skirmisher', '.7887. .D@K7. .|..|E ....~. 1.....', '.7GG7. .E..7. .|..|.', '.7887. .EEE!. .8..8.'),
    ],
    'infested_windthrow': [
        ('Silken bough', 'minecraft:spider', 'VVXXL. VX@wL. .h..wj ....e.', 'VwXXL. V...w.', '.Vw.L.'),
        ('Cocoon', 'goety:web_spider', '.LXXLV .LW@wV .hw.e. .....j .e....', '.LwwLV .ww..h', '.LXXVV ..w...'),
        ('Snapped crown', 'minecraft:spider', '.LXVXV LVw.@L w...hw ....e. f.....', '.LVwVV Lw...L', '.Vw.V. h....w'),
    ],
    'wilden_offering': [
        ('Horned altar', 'ars_nouveau:wilden_guardian', 'm6nn6m S.C@.S .Q..Q. .h..1.', '.6CC6. ..Q...', '.+66+.'),
        ('Hunter’s gate', 'ars_nouveau:wilden_hunter', '.7nn7. .6@C6. .Q..Q. 1....h ....s.', '.7QQ7. .6..6.', '.7887. .+..+.'),
    ],
}

# Easy, moderate, dangerous. Reuse a template only between identical loot tables.
MATCHES = {
    'bivouac': ('last_stand_1', 'highwaymans_stash_1', 'predators_cache_1'),
    'handcart': ('last_stand_2', 'highwaymans_stash_2', 'predators_cache_2'),
    'blind': ('infested_windthrow_1', 'poachers_hide_1', 'bears_larder_1'),
    'fishing': ('infested_windthrow_2', 'terror_bird_nest_1', 'terror_bird_nest_2'),
    'supplies': ('last_stand_3', 'feeding_ground_1', 'bears_larder_2'),
    'prospector': ('disturbed_cairn_1', 'burn_scar_1', 'predators_cache_3'),
    'forager': ('infested_windthrow_3', 'feeding_ground_2', 'bears_larder_3'),
    'apiary': ('failed_woodcutter_1', 'poachers_hide_2', 'wilden_offering_2'),
    'shrine': ('disturbed_cairn_2', 'burn_scar_2', 'wilden_offering_1'),
    'cellar': ('disturbed_cairn_3', 'burn_scar_2', 'wilden_offering_1'),
    'woodcutters': ('failed_woodcutter_2 failed_woodcutter_3', 'feeding_ground_1', 'bears_larder_2'),
    'charcoal': ('disturbed_cairn_2 disturbed_cairn_3', 'burn_scar_2', 'wilden_offering_1'),
}


def files():
    supply = {}
    for family, tiers in MATCHES.items():
        for name in ' '.join(tiers).split():
            if LOOT[supply.setdefault(name, family)] != LOOT[family]:
                raise ValueError(f'Conflicting supply tables for {name}')
    for name, plans in SITES.items():
        for i, (_, guard, *layers) in enumerate(plans, 1):
            key = f'{name}_{i}'
            resident = guard if isinstance(guard, dict) else dict(id=guard)
            # Exposed undead otherwise ignite before a daytime visitor reaches them.
            if resident['id'] in {'minecraft:zombie', 'goety:rattled'}:
                cap = dict(id='minecraft:leather_helmet', Count=1, tag=dict(Unbreakable=True))
                resident.update(ArmorItems=[{}, {}, {}, cap], ArmorDropChances=[FloatTag(0)]*3+[FloatTag(-1)])
            yield DATA/f'structures/guarded/{key}.nbt', template(supply[key], layers, resident)
