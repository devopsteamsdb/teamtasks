// State Management

export const state = {
    teams: [],
    members: [],
    projects: [],
    specialDays: [],
    currentTaskItem: null,
    currentProjectId: null,
    activeTeamFilter: null,
    activeMemberFilter: null,
    ownTasksOnly: false, // For a member who leads projects: hide the tasks of others in those projects
    statusFilter: null, // null until the user picks one; see getStatusFilter()
    currentMemberId: null,
    priorityFilter: 'all',
    searchTimeout: null,
    lastUpdateTimestamp: 0,
    viewMode: 'grid'
};

export function setViewMode(mode) {
    state.viewMode = mode;
}

export function setTeams(newTeams) {
    state.teams = newTeams;
}

export function setMembers(newMembers) {
    state.members = newMembers;
}

export function setProjects(newProjects) {
    state.projects = newProjects;
}

export function setSpecialDays(newSpecialDays) {
    state.specialDays = newSpecialDays;
}

export function setCurrentProjectId(id) {
    state.currentProjectId = id;
}

export function setCurrentTaskItem(item) {
    state.currentTaskItem = item;
}

export function setActiveTeamFilter(filter) {
    state.activeTeamFilter = filter;
}

export function setActiveMemberFilter(filter) {
    state.activeMemberFilter = filter;
}

export function setOwnTasksOnly(value) {
    state.ownTasksOnly = value;
    if (value) localStorage.setItem('ownTasksOnly', '1');
    else localStorage.removeItem('ownTasksOnly');
}

/** True when the active member filter is someone who leads at least one project. */
export function activeMemberLeadsProjects() {
    const member = String(state.activeMemberFilter || '').trim().toLowerCase();
    return Boolean(member) && state.projects.some(p =>
        (p.leader_names || []).some(name => String(name).trim().toLowerCase() === member));
}

export function setStatusFilter(filter) {
    state.statusFilter = filter;
}

export function setPriorityFilter(filter) {
    state.priorityFilter = filter;
}

export function setLastUpdateTimestamp(ts) {
    state.lastUpdateTimestamp = ts;
}

/** The status filter in effect. By default the projects page hides completed tasks. */
export function getStatusFilter() {
    if (state.statusFilter) return state.statusFilter;
    return (state.viewMode === 'grid' && state.activeTeamFilter !== 'archive') ? 'not-done' : 'all';
}
