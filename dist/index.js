const manifest = {"name":"OpenRAC Install Links"};
const API_VERSION = 2;
const internalAPIConnection = window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit;
if (!internalAPIConnection) {
    throw new Error('[@decky/api]: Failed to connect to the loader as the loader API was not initialized.');
}
let api;
try {
    api = internalAPIConnection.connect(API_VERSION, manifest.name);
}
catch {
    api = internalAPIConnection.connect(1, manifest.name);
}
const callable = api.callable;
const definePlugin = (fn) => (...args) => fn(...args);

const h = SP_REACT.createElement;
const status = callable("status");
const setEnabled = callable("set_enabled");

function ago(at) {
    const s = Math.max(0, Math.round(Date.now() / 1000 - at));
    if (s < 60) return `${s} s ago`;
    if (s < 3600) return `${Math.round(s / 60)} min ago`;
    return `${Math.round(s / 3600)} h ago`;
}

function Content() {
    const [st, setSt] = SP_REACT.useState(null);

    SP_REACT.useEffect(() => {
        let alive = true;
        const tick = async () => {
            try { const r = await status(); if (alive) setSt(r); } catch (e) {}
        };
        tick();
        const id = setInterval(tick, 1000);
        return () => { alive = false; clearInterval(id); };
    }, []);

    if (!st) return null;

    const problems = [];
    if (!st.handler) problems.push("Start the OpenRAC launcher once, so it registers its links.");
    if (!st.shortcut) problems.push("In the OpenRAC launcher, use Settings › Steam › Add to Steam, so it can be started for you.");

    return h(DFL.PanelSection, null,
        h(DFL.PanelSectionRow, null,
            h(DFL.ToggleField, {
                label: "Install buttons on openrac.dev",
                description: st.enabled
                    ? "On: Install opens the mod in the OpenRAC launcher"
                    : "Off: Steam's browser shows its error page",
                checked: !!st.enabled,
                onChange: async (v) => { await setEnabled(v); const r = await status(); setSt(r); },
            })),
        ...problems.map((p, i) => h(DFL.PanelSectionRow, { key: `p${i}` },
            h(DFL.Field, { label: "Needed", description: p }))),
        st.history.length
            ? h(DFL.PanelSectionRow, null,
                h(DFL.Field, {
                    label: "Recent",
                    description: h("div", null, ...st.history.slice().reverse().map((e, i) =>
                        h("div", { key: i }, `${ago(e.at)}: ${e.text}`))),
                }))
            : null,
    );
}

var index = definePlugin(() => ({
    name: "OpenRAC Install Links",
    titleView: h("div", { className: DFL.staticClasses.Title }, "OpenRAC Install Links"),
    content: h(Content, null),
    icon: h("svg", { viewBox: "0 0 24 24", width: "1em", height: "1em", fill: "currentColor" },
        h("path", { d: "M5 20h14v-2H5v2zm7-18-1.4 1.4L15.2 8H3v2h12.2l-4.6 4.6L12 16l7-7-7-7z", transform: "rotate(90 12 12)" })),
}));

export { index as default };
