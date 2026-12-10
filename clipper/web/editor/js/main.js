/* Editing page entry: #home (inbox + projects) or #p-<project id> (the editor). */
import { html, render, useState, useEffect } from "../vendor/preact-htm.js";
import { Home } from "./home.js";
import { Editor } from "./editor.js";

function route() {
  const m = location.hash.match(/^#p-([a-z0-9]{6,32})$/);
  return m ? { view: "editor", id: m[1] } : { view: "home" };
}

function App() {
  const [r, setR] = useState(route());
  useEffect(() => {
    const on = () => setR(route());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return r.view === "editor" ? html`<${Editor} key=${r.id} id=${r.id} />` : html`<${Home} />`;
}

const root = document.getElementById("root");
root.textContent = "";
render(html`<${App} />`, root);
