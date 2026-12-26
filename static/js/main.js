// Main Entry Point
import * as API from './api.js';
import * as UI from './ui.js?v=9';
import * as Events from './events.js?v=9';
import * as Utils from './utils.js';
import { state, setTeams, setMembers, setProjects, setSpecialDays, setLastUpdateTimestamp, setActiveTeamFilter, setActiveMemberFilter, setOwnTasksOnly, setStatusFilter, setPriorityFilter, setCurrentTaskItem } from './state.js';
import { subscribeLiveSync } from './live_sync.js';
import { initNavbarMenu } from './navbar_menu.js';
import { initKeyboard } from './keyboard.js';

// Expose for global coordination (e.g. AI Assistant)
window.mainUI = UI;
window.mainEvents = Events;
window.mainState = state;
window.setCurrentTaskItem = setCurrentTaskItem;

let isUpdating = false;
let isCheckingVersion = false;

async function checkForUpdates() {
    if (isUpdating || isCheckingVersion || document.hidden) return;
    isCheckingVersion = true;
    try {
        const data = await API.fetchVersion();
        if (data && data.timestamp && state.lastUpdateTimestamp && data.timestamp > state.lastUpdateTimestamp) {
            if (UI.isAnyModalOpen()) {
                UI.setPendingRefresh(true);
                return;
            }
            isUpdating = true;
            try {
                setLastUpdateTimestamp(data.timestamp);
                await UI.refreshContent(Events.attachEventListeners);
            } finally {
                isUpdating = false;
            }
        }
    } catch (e) {
        isUpdating = false;
    } finally {
        isCheckingVersion = false;
    }
}

/** Data embedded in the page by the server; falls back to the API if it is missing. */
async function loadInitialData() {
    const embedded = document.getElementById('bootstrapData');
    if (embedded) {
        try {
            return JSON.parse(embedded.textContent);
        } catch (e) {
            console.error('Invalid embedded data, loading from API:', e);
        }
    }
    const [teams, members, projects, version, specialDays] = await Promise.all([
        API.fetchTeams(),
        API.fetchMembers(),
        API.fetchProjects(),
        API.fetchVersion(),
        API.fetchSpecialDays()
    ]);
    return { teams, members, projects, version, specialDays };
}

async function init() {
    UI.updateDOMElements();
    UI.initializeFlatpickr();

    // Load Initial Data
    const { teams, members, projects, version: versionData, specialDays, currentMemberId } = await loadInitialData();

    state.currentMemberId = currentMemberId || null;
    setTeams(teams);
    setMembers(members);
    setProjects(projects);
    setSpecialDays(specialDays || []);
    if (versionData) {
        setLastUpdateTimestamp(versionData.timestamp);
    }

    UI.populateDropdowns();
    UI.populateProjectDropdowns();
    UI.populateProjectTeamCheckboxes();
    UI.populateProjectLeaderCheckboxes();
    UI.populateMemberCheckboxes();
    UI.setLastListenersCallback(Events.attachEventListeners);
    Events.attachEventListeners();
    Events.attachGlobalListeners();
    initKeyboard();
    initNavbarMenu();

    // Start fast polling (every 1.5 seconds) and check on tab visibility restore
    setInterval(checkForUpdates, 1500);
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) {
            checkForUpdates();
        }
    });

    // Live cross-tab sync listener
    subscribeLiveSync(async () => {
        await UI.refreshContent(Events.attachEventListeners);
    });

    // Initial State from URL / LocalStorage
    const urlParams = new URLSearchParams(window.location.search);
    const mode = urlParams.get('mode');
    const teamId = urlParams.get('team');
    const storedTeamId = localStorage.getItem('activeTeamFilter');

    if (mode === 'archive') {
        setActiveTeamFilter('archive');
        localStorage.setItem('activeTeamFilter', 'archive');
    } else if (teamId) {
        setActiveTeamFilter(teamId);
        localStorage.setItem('activeTeamFilter', teamId);
    } else if (storedTeamId) {
        setActiveTeamFilter(storedTeamId);
        if (storedTeamId === 'archive') {
            const url = new URL(window.location);
            url.searchParams.set('mode', 'archive');
            window.history.replaceState({}, '', url);
            await UI.refreshContent(Events.attachEventListeners);
            return;
        } else {
            const url = new URL(window.location);
            url.searchParams.set('team', storedTeamId);
            window.history.replaceState({}, '', url);
        }
    } else {
        setActiveTeamFilter(null);
    }

    const urlStatus = urlParams.get('status');
    const storedStatus = urlStatus || localStorage.getItem('activeStatusFilter');
    if (storedStatus) {
        setStatusFilter(storedStatus);
    }

    const storedPriority = localStorage.getItem('activePriorityFilter');
    if (storedPriority) {
        setPriorityFilter(storedPriority);
        if (UI.elements.filterPriority) {
            UI.elements.filterPriority.value = storedPriority;
        }
    }

    const storedMember = localStorage.getItem('activeMemberFilter');
    if (storedMember) {
        setActiveMemberFilter(storedMember);
    }
    setOwnTasksOnly(localStorage.getItem('ownTasksOnly') === '1');

    const urlView = urlParams.get('view');
    const storedView = urlView || localStorage.getItem('teamtasks_view_mode') || 'grid';
    UI.switchViewMode(storedView);

    UI.applyFilters();

    // Open specific task from URL parameter if provided (e.g. from Admin page or direct link)
    const openTaskId = urlParams.get('open_task') || urlParams.get('task');
    if (openTaskId) {
        setTimeout(() => {
            if (typeof window.openTaskEditModal === 'function') {
                window.openTaskEditModal(openTaskId);
            }
        }, 250);
    }
}

// Run init when DOM is ready
document.addEventListener('DOMContentLoaded', init);
