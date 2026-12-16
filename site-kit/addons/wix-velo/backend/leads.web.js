// Wix (Velo) backend — paste as  backend/leads.web.js
// Saves leads from patterns/lead-first-form.html into a "Leads" CMS collection (visitors: no access).
// Edit SERVICES and the fields to match your form.
import { Permissions, webMethod } from 'wix-web-module';
import wixData from 'wix-data';

const SERVICES = ['service_a', 'service_b', 'other'];
const OPTS = { suppressAuth: true };   // the web method writes; visitors never touch the collection
const text = (v, n) => (v ? String(v).trim().slice(0, n) : null);

export const saveLead = webMethod(Permissions.Anyone, async (d) => {
  const phone = String(d?.contact?.phone || '').replace(/\D/g, '');
  if (!SERVICES.includes(d?.service)) throw new Error('Unknown service');
  if (!text(d?.contact?.name, 120)) throw new Error('Name is required');
  if (phone.length < 10) throw new Error('Phone is required');
  if (!/^\d{5}$/.test(d?.zip || '')) throw new Error('ZIP is required');
  const item = await wixData.insert('Leads', {
    title: text(d.contact.name, 120), phone: phone.slice(-10), email: text(d.contact.email, 200),
    service: d.service, timing: text(d.timing, 40), zip: d.zip, consentToContact: true, stage: 'lead', source: 'website',
  }, OPTS);
  return { leadId: item._id };
});

export const addLeadDetails = webMethod(Permissions.Anyone, async (leadId, d) => {
  const item = await wixData.get('Leads', leadId, OPTS);
  if (!item || item.stage !== 'lead') throw new Error('Lead not found');
  Object.assign(item, { stage: 'lead + details', email: text(d?.contact?.email, 200) || item.email, notes: text(d?.notes, 2000) });
  await wixData.update('Leads', item, OPTS);
  return { ok: true };
});
