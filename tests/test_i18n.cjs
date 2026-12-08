const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createTranslator}=require('../app/static/i18n.js');
const catalog=JSON.parse(fs.readFileSync('app/static/translations/es.json','utf8'));
const t=createTranslator(catalog);
for(const [en,es] of Object.entries(catalog)) {
 assert(en.trim() && es.trim());
 const tokens=text=>[...new Set([...text.matchAll(/\{(\d+)\}/g)].map(match=>match[1]))].sort();
 assert.deepEqual(tokens(en),tokens(es),en);
 assert.equal(t(en,'en'),en);
 if(!/\{\d+\}/.test(en)) assert.equal(t(en,'es'),es,en);
}
assert.equal(t('  Sign in  ','es'),'  Iniciar sesión  ');
assert.equal(t('Account: Guest (student)','es'),'Cuenta: Guest (estudiante)');
assert.equal(t('Unknown custom rack name','es'),'Unknown custom rack name');
assert.equal(t('3 days ago','es'),'hace 3 días');
assert.equal(t('Centro de Estudiante · Estimated capacity: 18–20 spaces','es'),'Centro de Estudiante · Capacidad estimada: 18–20 espacios');
assert.equal(t('2. Racks at Ingeniería Agrícola','es'),'2. Racks en Ingeniería Agrícola');
assert.equal(t('18–20 total spaces − 2 detected vehicles = 16–18 estimated free spaces.','es'),'18–20 espacios totales − 2 vehículos detectados = 16–18 espacios libres estimados.');
assert.equal(t('0 of 44 racks have confirmed GPS positions. Nearest-rack results cover only mapped racks. Unmapped racks may be closer.','es'),'0 de 44 racks tienen coordenadas GPS confirmadas. La búsqueda incluye solo racks con coordenadas. Puede haber racks sin registrar más cerca.');
assert.equal(t('Enter a number from 0 to 20 for this rack.','es'),'Escribe un número entre 0 y 20 para este rack.');
const scan='AI estimate: YOLO detected 2 bicycles in the photo (4.2s). 6–7 of 8–9 spaces estimated free at Centro de Estudiante, 22.2–25% full. Different views gave conflicting or overlapping detections. Check the numbered boxes carefully. Electric scooter counting is unavailable with this model.';
const spanish=t(scan,'es');assert(spanish.includes('detectó 2 bicicletas'));assert(spanish.includes('6–7 espacios libres de 8–9'));assert(!spanish.includes('Different views'));assert(!spanish.includes('Electric scooter'));
assert.equal(t('Hide confirmation password','es'),'Ocultar confirmación de contraseña');
console.log('PASS: translation catalog, placeholder integrity, whitespace, unknown names, counts, capacity ranges, GPS messages, scan warnings, account errors, English fallback.');
