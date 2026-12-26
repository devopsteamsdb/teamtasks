// Navbar filters menu: when the filters do not fit in one row they collapse into a dropdown.
// State lives in classes on .navbar itself, so it survives refreshes that replace its content.

function getNavbar() {
    return document.querySelector('.navbar');
}

function setMenuOpen(open) {
    const navbar = getNavbar();
    if (!navbar) return;
    navbar.classList.toggle('filters-open', open);
    const btn = document.getElementById('filtersMenuBtn');
    if (btn) btn.setAttribute('aria-expanded', String(open));
}

function countActiveFilters() {
    const isSet = id => {
        const el = document.getElementById(id);
        // 'not-done' is the normal state, not a filter the user added
        return !!el && !!el.value && el.value !== 'all' && el.value !== 'not-done';
    };
    return document.querySelectorAll('.navbar .filter-team-btn.active').length
        + (isSet('filterStatus') ? 1 : 0)
        + (isSet('filterPriority') ? 1 : 0);
}

/** Collapse or expand the filters by available width, and update the active filters counter. */
export function syncNavbarMenu() {
    const navbar = getNavbar();
    const btn = document.getElementById('filtersMenuBtn');
    if (!navbar || !btn) return;

    // Measure with the filters laid out in the row
    navbar.classList.remove('navbar-compact');
    const compact = navbar.scrollWidth > navbar.clientWidth;
    navbar.classList.toggle('navbar-compact', compact);
    setMenuOpen(compact && navbar.classList.contains('filters-open'));

    const count = countActiveFilters();
    const badge = document.getElementById('filtersMenuCount');
    if (badge) {
        badge.textContent = count;
        badge.hidden = count === 0;
    }
}

export function initNavbarMenu() {
    const navbar = getNavbar();
    if (!navbar) return;

    document.addEventListener('click', (e) => {
        if (e.target.closest('#filtersMenuBtn')) {
            setMenuOpen(!navbar.classList.contains('filters-open'));
        } else if (e.target.isConnected && !e.target.closest('#filtersMenu')) {
            setMenuOpen(false);
        }
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && navbar.classList.contains('filters-open')) {
            setMenuOpen(false);
            const btn = document.getElementById('filtersMenuBtn');
            if (btn) btn.focus();
        }
    });

    window.addEventListener('resize', syncNavbarMenu);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(syncNavbarMenu);
    syncNavbarMenu();
}
