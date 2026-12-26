// Keyboard access: open tasks with Enter/Space, and keep focus inside an open dialog.

const CLICKABLE = '.task-item, [data-task-id][tabindex], .close-modal, .close-modal-create, .close-modal-project';
const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex="0"]';

let returnFocusTo = null;

function getOpenModal() {
    return Array.from(document.querySelectorAll('.modal[role="dialog"]')).find(m => m.style.display === 'block');
}

/** Move focus into a dialog that was just opened, and remember where to return it. */
export function focusModal(modal, target = null) {
    if (!modal) return;
    if (!modal.contains(document.activeElement)) returnFocusTo = document.activeElement;
    const el = target || modal.querySelector('.modal-content');
    if (el) el.focus({ preventScroll: true });
}

export function restoreFocus() {
    if (returnFocusTo && returnFocusTo.isConnected) returnFocusTo.focus({ preventScroll: true });
    returnFocusTo = null;
}

export function initKeyboard() {
    document.addEventListener('keydown', (e) => {
        if ((e.key === 'Enter' || e.key === ' ') && !e.repeat && e.target.matches && e.target.matches(CLICKABLE)) {
            e.preventDefault();
            e.target.click();
            return;
        }

        const modal = e.key === 'Tab' ? getOpenModal() : null;
        if (!modal) return;
        const items = Array.from(modal.querySelectorAll(FOCUSABLE)).filter(el => el.offsetParent !== null);
        if (items.length === 0) return;
        const first = items[0];
        const last = items[items.length - 1];
        const active = document.activeElement;
        const isInside = modal.contains(active);
        if (e.shiftKey && (active === first || !items.includes(active))) {
            e.preventDefault();
            last.focus();
        } else if (!e.shiftKey && (active === last || !isInside)) {
            e.preventDefault();
            first.focus();
        }
    });
}
