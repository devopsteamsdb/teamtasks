// When the sign-in session ends, API calls answer 401: reload so the server sends the user to sign in.
(() => {
    const originalFetch = window.fetch;
    window.fetch = async (...args) => {
        const response = await originalFetch(...args);
        if (response.status === 401) {
            const data = await response.clone().json().catch(() => null);
            if (data && data.login_required) window.location.reload();
        }
        return response;
    };
})();
