// Wix (Velo) page code for the page holding the form in an HTML embed named #leadForm.
import { saveLead, addLeadDetails } from 'backend/leads.web';

$w.onReady(() => {
  $w('#leadForm').onMessage(async ({ data: msg }) => {
    if (!msg || msg.source !== 'lead-form') return;
    try {
      if (msg.kind === 'lead') {
        const { leadId } = await saveLead(msg.data);
        $w('#leadForm').postMessage({ source: 'lead-host', leadId });
      } else if (msg.kind === 'details' && msg.leadId) {
        await addLeadDetails(msg.leadId, msg.data);
      }
    } catch (err) {
      console.error('Lead save failed', err);
      $w('#leadForm').postMessage({ source: 'lead-host', error: true });
    }
  });
});
