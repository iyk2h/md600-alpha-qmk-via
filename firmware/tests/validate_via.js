/* SPDX-License-Identifier: GPL-2.0-or-later */
'use strict';
// npm ci --prefix firmware/tests/via_reader_check --ignore-scripts
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const warnings = [];
const warn = console.warn;
console.warn = (...args) => warnings.push(args.join(' '));
const reader = require('./via_reader_check/node_modules/@the-via/reader');
console.warn = warn;
const definition = JSON.parse(fs.readFileSync(path.join(root, 'via/md600_alpha_rgb_v3.json')));
assert(reader.isKeyboardDefinitionV3(definition), 'official V3 schema rejected input');
const converted = reader.keyboardDefinitionV3ToVIADefinitionV3(definition);
assert(reader.isVIADefinitionV3(converted), 'official V3 conversion rejected output');
const evidence = JSON.parse(fs.readFileSync(path.join(root, '../matrix/matrix_evidence.json')));
const expected = new Set();
const labels = new Map();
for (const half of Object.values(evidence.halves)) {
    for (const entry of half.entries) {
        if (entry.physical_key_identified) {
            const key = `${entry.logical_row},${entry.column}`;
            expected.add(key);
            labels.set(key, entry.label);
        }
    }
}
const keys = converted.layouts.keys;
const actual = new Set(keys.map(k => `${k.row},${k.col}`));
assert.equal(keys.length, 64);
assert.equal(actual.size, 64, 'duplicate matrix coordinate');
assert.deepEqual([...actual].sort(), [...expected].sort(), 'VIA coordinates differ from stock-derived physical keys');
assert.deepEqual(definition.matrix, {rows: 12, cols: 8});
assert.equal(converted.vendorProductId, 0x4D41A600);
for (const key of keys) {
    assert(key.row >= 0 && key.row < 12 && key.col >= 0 && key.col < 8);
    assert(key.w > 0 && key.h > 0);
}
for (let i = 0; i < keys.length; i++) {
    for (let j = i + 1; j < keys.length; j++) {
        const a = keys[i], b = keys[j];
        assert(!(a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h), 'overlapping displayed keys');
    }
}
const countLabel = label => [...labels.values()].filter(x => x === label).length;
assert.equal(countLabel('B'), 2);
assert.equal(countLabel('Fn'), 2);
assert.equal([...labels.values()].filter(x => /Space/.test(x)).length, 2);
assert.equal(definition.customKeycodes.length, 7);
assert.deepEqual(definition.keycodes, ['qmk_rgb_matrix_keycodes']);
const lighting = definition.menus[0].content[0].content;
assert.equal(lighting.length, 4);
assert.deepEqual(lighting.map(control => control.content.slice(1)), [[3, 1], [3, 2], [3, 3], [3, 4]]);
assert.deepEqual(lighting[1].options, ['Off', 'Solid Color', 'Breathing', 'Cycle All', 'Cycle Left/Right']);
const version = JSON.parse(fs.readFileSync(path.join(__dirname, 'via_reader_check/node_modules/@the-via/reader/package.json'))).version;
const report = {
    passed: true, validator: '@the-via/reader', validator_version: version,
    hardware_access: false, schema_valid: true, conversion_valid: true,
    physical_keys: keys.length, unique_matrix_coordinates: actual.size,
    matrix_matches_stock_evidence: true, display_overlap: false,
    duplicate_physical_labels_preserved: ['B', 'Space', 'Fn'],
    rgb_menu_protocol: {channel: 3, value_ids: [1, 2, 3, 4], effects: lighting[1].options},
    usb_identifier: '4D41:A600', usb_identifier_status: 'private prototype, not a registered VID claim',
    dependency_startup_warning_count: warnings.length,
    dependency_warning_examples: warnings.slice(0, 2),
    not_tested: ['real USB authorization', 'VIA hardware remap round trip', 'physical keycap dimensions'],
};
fs.writeFileSync(path.join(root, 'via_validation.json'), JSON.stringify(report, null, 2) + '\n');
console.log(`VIA V3 valid via @the-via/reader ${version}; 64 unique stock-matched positions; no overlap; 7 custom keycodes`);
console.log(`Dependency initialization emitted ${warnings.length} upstream schema warnings (recorded in via_validation.json).`);
