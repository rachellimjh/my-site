import { esc } from './panels.js';

/** The contact form. Web3Forms turns each message into an email to whoever owns the key. */
const ENDPOINT = 'https://api.web3forms.com/submit';
const FAILED = "That didn't send. Try again, or message me on LinkedIn.";

const draft = { name: '', email: '', message: '' }; // kept while visitors look at other pages

export function formHtml(key) {
  if (!key && !import.meta.env.DEV) return ''; // never show visitors a form that can't send
  return `<form class="lp-form">
      <label>Name<input name="name" autocomplete="name" maxlength="100" required value="${esc(draft.name)}" /></label>
      <label>Email<input name="email" type="email" autocomplete="email" maxlength="200" required value="${esc(draft.email)}" /></label>
      <label class="wide">Message<textarea name="message" rows="4" maxlength="5000" required>${esc(draft.message)}</textarea></label>
      <input class="lp-trap" type="checkbox" name="botcheck" tabindex="-1" aria-hidden="true" />
      <div class="wide"><button>Send</button><p role="status"></p></div>
    </form>`;
}

export function handleForm(page, key) {
  page.addEventListener('input', (e) => {
    if (e.target.form?.matches('.lp-form') && e.target.name in draft) draft[e.target.name] = e.target.value;
  });
  page.addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target;
    const button = form.querySelector('button');
    const status = form.querySelector('[role=status]');
    if (!key) {
      status.textContent = 'Not connected yet: add formKey to content/laptop.json.';
      return;
    }
    button.disabled = true;
    status.textContent = 'Sending...';
    try {
      const res = await fetch(ENDPOINT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({
          access_key: key,
          subject: `${draft.name} said hello on your website`,
          from_name: draft.name,
          ...draft,
          botcheck: form.botcheck.checked,
        }),
        signal: AbortSignal.timeout(15_000),
      });
      if (!res.ok || !(await res.json()).success) throw new Error(`form service: ${res.status}`);
      Object.assign(draft, { name: '', email: '', message: '' });
      for (const field of form.querySelectorAll('label > *')) field.value = '';
      status.textContent = "Sent! I'll get back to you soon.";
    } catch (err) {
      console.error(err);
      status.textContent = FAILED; // what they typed stays in the form
    } finally {
      button.disabled = false;
    }
  });
}
