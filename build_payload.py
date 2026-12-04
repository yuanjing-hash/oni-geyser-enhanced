"""Build the portable payload from the verified, untouched backup."""
import copy
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKUP = Path((ROOT / 'evidence/backup-path.txt').read_text(encoding='utf-8-sig').strip())
MODS = BACKUP / 'mods'
PAYLOAD = ROOT / 'package/payload'
LOCAL = PAYLOAD / 'local/CustomizeGeyserComplete'
LOCAL.mkdir(parents=True, exist_ok=True)

original = json.loads((MODS / 'CustomizeGeyser.json').read_text(encoding='utf-8-sig'))
config = copy.deepcopy(original)
more_ids = {p.name.removeprefix('geyser_') for p in (MODS / 'Steam/3829424242/anim/assets').iterdir()}
assert len(config['Geysers']) == 51 and len(more_ids) == 20

for geyser in config['Geysers']:
    for field in ('minRatePerCycle', 'maxRatePerCycle'):
        geyser[field] = round(geyser[field] * 1.2, 8)
    for field in ('minYearLength', 'maxYearLength'):
        geyser[field] = round(geyser[field] * 0.8, 8)
    # Fix a pre-existing incorrect element link in the steel description.
    if geyser['id'] == 'molten_steel':
        geyser['Description'] = geyser['Description'].replace('MOLTENALUMINUM', 'MOLTENSTEEL')

templates = {entry.get('geyser'): entry for entry in original['Tunings']}
for geyser_id in sorted(more_ids):
    if geyser_id.endswith('_volcano'):
        template_id = 'molten_iron'
    elif geyser_id in ('phosphorus_spring', 'sucrose_spring'):
        template_id = 'liquid_sulfur'
    elif geyser_id in ('super_coolant_spring', 'liquid_methane_spring'):
        template_id = 'liquid_co2'
    elif geyser_id == 'oxygen_vent':
        template_id = 'slimy_po2'
    else:
        template_id = 'hot_water'
    tuning = copy.deepcopy(templates[template_id])
    tuning['geyser'] = geyser_id
    if geyser_id == 'sucrose_volcano':
        tuning['temperatureModifier'] = 0.0
    if geyser_id == 'sucrose_spring':
        tuning['temperatureModifier'] = 5.0
    config['Tunings'].append(tuning)

(PAYLOAD / 'CustomizeGeyser.json').write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
source = MODS / 'Steam/1861107947'
for name in ('strings_zh.pot', 'strings_.pot', 'strings_NEW.pot', 'element IDs.txt', 'default geyser IDs.txt', 'Changelog.md', 'CustomizeGeyser - README.txt'):
    shutil.copy2(source / name, LOCAL / name)
shutil.copytree(MODS / 'Steam/3829424242/anim', LOCAL / 'anim', dirs_exist_ok=True)
(LOCAL / 'mod.yaml').write_text('title: "自定义间歇泉·完整中文版"\ndescription: "51 种泉完整接管、中文类型切换与跨电脑配置。"\nstaticID: CustomizeGeyser\n', encoding='utf-8')
(LOCAL / 'mod_info.yaml').write_text('supportedContent: ALL\nminimumSupportedBuild: 764025\nAPIVersion: 2\nversion: 1.0.36.1\n', encoding='utf-8')

# Preserve existing translations and add missing morph label keys.
translation = (LOCAL / 'strings_zh.pot').read_text(encoding='utf-8-sig')
translation = translation.replace('msgctxt "CustomizeGeyser.LOCSTRINGS.Enabled_ToolTip"\nmsgid ""\nmsgstr ""', 'msgctxt "CustomizeGeyser.LOCSTRINGS.Enabled_ToolTip"\nmsgid "Enable geyser customization"\nmsgstr "启用间歇泉自定义配置"')
for geyser in config['Geysers']:
    key = 'CustomizeGeyser.TAG.geyser_' + geyser['id']
    if f'msgctxt "{key}"' in translation:
        continue
    name = re.sub(r'<[^>]+>', '', geyser['Name'])
    translation += '\nmsgctxt ' + json.dumps(key) + '\nmsgid ' + json.dumps('geyser_' + geyser['id']) + '\nmsgstr ' + json.dumps(name, ensure_ascii=False) + '\n'
(LOCAL / 'strings_zh.pot').write_text(translation, encoding='utf-8')

rows = ['名称\t内部 ID\t基础喷发温度（摄氏度）\t来源']
for geyser in config['Geysers']:
    name = re.sub(r'<[^>]+>', '', geyser['Name'])
    origin = '已接管更多间歇泉' if geyser['id'] in more_ids else '自定义间歇泉或游戏原有'
    rows.append(f"{name}\t{geyser['id']}\t{geyser['temperature']-273.15:.2f}\t{origin}")
(ROOT / 'package/泉类型对照表.tsv').write_text('\n'.join(rows) + '\n', encoding='utf-8-sig')

# Compare actual formulas across independent random rolls.
for old, new in zip(original['Geysers'], config['Geysers']):
    assert old['id'] == new['id'] and old['element'] == new['element']
    for roll in (0, .13, .5, .87, 1):
        def interpolate(row, low, high):
            return row[low] + (row[high] - row[low]) * roll
        rate_before = interpolate(old, 'minRatePerCycle', 'maxRatePerCycle')
        rate_after = interpolate(new, 'minRatePerCycle', 'maxRatePerCycle')
        season_before = interpolate(old, 'minYearLength', 'maxYearLength')
        season_after = interpolate(new, 'minYearLength', 'maxYearLength')
        assert abs(rate_after / rate_before - 1.2) < 1e-7
        assert abs(season_after / season_before - .8) < 1e-7
    if old['id'] in more_ids:
        assert (LOCAL / 'anim/assets' / old['anim'].removesuffix('_kanim')).is_dir()
assert more_ids <= {t.get('geyser') for t in config['Tunings']}
print('Validated 51 IDs, 20 animation sets, 20 migrated tuning rules, rate x1.2 and seasons x0.8.')
