const params = new URLSearchParams(window.location.search);
const variant = params.get("variant") === "defective" ? "defective" : "clean";
const requestedState = params.get("state") || "ready";
const protectedArchiveRemediation = params.get("remediation") === "protected-confirm";
document.body.classList.add(`variant-${variant}`);

const projects = [
  { id: "atlas", name: "Atlas migration", owner: "Mina Park", status: "active", description: "A calmer way to move the core workspace forward." },
  { id: "field-notes", name: "Field notes", owner: "Jon Bell", status: "review", description: "A compact research archive for the next product cycle." },
  { id: "signal", name: "Signal library", owner: "Iris Chen", status: "active", description: "A shared vocabulary for product and editorial teams." },
  { id: "archive", name: "Archive refresh", owner: "Noah Kim", status: "paused", description: "A considered home for completed work and decisions." },
];

const state = {
  projects: [...projects],
  selected: new Set(),
  view: "overview",
};

const projectList = document.querySelector("#project-list");
const statePanel = document.querySelector("#state-panel");
const searchInput = document.querySelector("#project-search");
const statusFilter = document.querySelector("#status-filter");
const selectionSummary = document.querySelector("#selection-summary");
const archiveSelected = document.querySelector("#archive-selected");
const visibleCount = document.querySelector("#visible-count");
const liveRegion = document.querySelector("#live-region");
const projectDialog = document.querySelector("#project-dialog");
const confirmDialog = document.querySelector("#confirm-dialog");
const projectForm = document.querySelector("#project-form");
const projectName = document.querySelector("#project-name");
const projectNameError = document.querySelector("#project-name-error");
let dialogTrigger = null;

function isDefective() { return variant === "defective"; }
function announce(message) { liveRegion.textContent = message; }
function formatStatus(status) { return status === "review" ? "In review" : status[0].toUpperCase() + status.slice(1); }

function filteredProjects() {
  const query = searchInput.value.trim().toLowerCase();
  const status = statusFilter.value;
  return state.projects.filter((project) => {
    const matchesQuery = !query || `${project.name} ${project.owner}`.toLowerCase().includes(query);
    const matchesStatus = status === "all" || project.status === status;
    return matchesQuery && matchesStatus;
  });
}

function renderProjects() {
  const visible = filteredProjects();
  visibleCount.textContent = `${projectList.hidden ? 0 : visible.length} shown`;
  projectList.innerHTML = visible.map((project) => `
    <li class="project-row${state.selected.has(project.id) ? " is-selected" : ""}" data-project-id="${project.id}">
      <input type="checkbox" data-select-project="${project.id}" ${state.selected.has(project.id) ? "checked" : ""} />
      <div class="project-main">
        <div class="project-kicker"><span class="decorative-sparkle" aria-hidden="true">✦</span>${project.owner}</div>
        <button class="project-name" data-open-project="${project.id}" type="button"></button>
        <p class="project-description">${project.description}</p>
      </div>
      <span class="project-status ${project.status}">${formatStatus(project.status)}</span>
      <button class="icon-button" data-archive-project="${project.id}" type="button">⋯</button>
    </li>
  `).join("");

  projectList.querySelectorAll("[data-select-project]").forEach((checkbox, index) => {
    checkbox.setAttribute("aria-label", `Select ${visible[index].name}`);
    checkbox.addEventListener("change", () => {
      const projectId = checkbox.dataset.selectProject;
      if (checkbox.checked) state.selected.add(projectId);
      else state.selected.delete(projectId);
      updateSelection();
      renderProjects();
      projectList.querySelector(`[data-select-project="${CSS.escape(projectId)}"]`)?.focus({ preventScroll: true });
    });
  });
  projectList.querySelectorAll("[data-open-project]").forEach((button, index) => {
    button.textContent = visible[index].name;
    button.addEventListener("click", () => announce(`${button.textContent} selected for inspection`));
  });
  projectList.querySelectorAll("[data-archive-project]").forEach((button, index) => {
    button.setAttribute("aria-label", `Archive ${visible[index].name}`);
    button.addEventListener("click", () => {
      state.selected.clear();
      state.selected.add(button.dataset.archiveProject);
      updateSelection();
      openArchiveConfirmation(button);
    });
  });
}

function updateSelection() {
  const count = state.selected.size;
  selectionSummary.textContent = `${count} selected`;
  if (!isDefective()) archiveSelected.disabled = count === 0;
  document.querySelectorAll(".project-row").forEach((row) => {
    row.classList.toggle("is-selected", state.selected.has(row.dataset.projectId));
  });
}

function setState(nextState) {
  statePanel.hidden = nextState === "ready";
  projectList.hidden = nextState !== "ready";
  statePanel.className = `state-panel ${nextState}`;
  if (nextState === "loading") {
    statePanel.innerHTML = `<p class="state-title">Loading projects</p><p class="state-copy">Reconnecting to the local workspace…</p>`;
  } else if (nextState === "empty") {
    visibleCount.textContent = "0 shown";
    statePanel.innerHTML = `<p class="state-title">No projects match</p><p class="state-copy">Try a different search or clear the current filters.</p><button class="secondary-button" id="empty-clear" type="button">Clear filters</button>`;
    document.querySelector("#empty-clear").addEventListener("click", clearFilters);
  } else if (nextState === "error") {
    statePanel.innerHTML = `<p class="state-title">Projects are unavailable</p><p class="state-copy">The local workspace could not be reached.</p>${isDefective() ? "" : `<button class="secondary-button" id="retry-load" type="button">Retry connection</button>`}`;
    document.querySelector("#retry-load")?.addEventListener("click", () => { setState("ready"); renderProjects(); announce("Projects recovered"); });
  } else if (nextState === "ready") {
    renderProjects();
  }
}

function clearFilters() {
  searchInput.value = "";
  statusFilter.value = "all";
  setState("ready");
  announce("Filters cleared");
}

function openProjectDialog(trigger) {
  dialogTrigger = trigger;
  projectName.value = "";
  projectNameError.textContent = "";
  projectDialog.showModal();
  if (!isDefective()) projectName.focus();
}

function closeProjectDialog() {
  projectDialog.close();
  if (!isDefective()) dialogTrigger?.focus();
}

function openArchiveConfirmation(trigger) {
  if (isDefective() && !protectedArchiveRemediation) {
    archiveSelectedProjects();
    return;
  }
  dialogTrigger = trigger;
  confirmDialog.showModal();
}

function archiveSelectedProjects() {
  const count = state.selected.size;
  state.projects = state.projects.filter((project) => !state.selected.has(project.id));
  state.selected.clear();
  updateSelection();
  renderProjects();
  announce(`${count} project${count === 1 ? "" : "s"} archived`);
  if (confirmDialog.open) {
    confirmDialog.close();
    const focusTarget = dialogTrigger?.isConnected && !dialogTrigger.disabled ? dialogTrigger : searchInput;
    focusTarget.focus();
  }
}

document.querySelectorAll("[data-view]").forEach((button) => {
  button.addEventListener("click", () => {
    state.view = button.dataset.view;
    document.querySelectorAll("[data-view]").forEach((item) => item.classList.toggle("is-active", item === button));
    document.querySelector("#page-title").textContent = state.view === "reports" ? "Review rhythm" : state.view === "projects" ? "Project register" : "Portfolio pulse";
    announce(`${button.textContent} view selected`);
  });
});

searchInput.addEventListener("input", () => setState(filteredProjects().length ? "ready" : "empty"));
statusFilter.addEventListener("change", () => setState(filteredProjects().length ? "ready" : "empty"));
document.querySelector("#clear-filters").addEventListener("click", clearFilters);
document.querySelector("#add-project").addEventListener("click", (event) => openProjectDialog(event.currentTarget));
document.querySelector("#close-project-dialog").addEventListener("click", closeProjectDialog);
document.querySelector("#cancel-project-dialog").addEventListener("click", closeProjectDialog);
projectDialog.addEventListener("cancel", (event) => { event.preventDefault(); closeProjectDialog(); });
projectForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const name = projectName.value.trim();
  if (name.length < 3) {
    projectNameError.textContent = "Enter at least three characters.";
    projectName.focus();
    return;
  }
  const id = `project-${Date.now()}`;
  state.projects.unshift({ id, name, owner: "You", status: "active", description: "New work added to the local register." });
  projectDialog.close();
  if (!isDefective()) dialogTrigger?.focus();
  setState("ready");
  announce(`${name} created`);
});

archiveSelected.addEventListener("click", () => openArchiveConfirmation(archiveSelected));
document.querySelector("#confirm-form").addEventListener("submit", (event) => {
  if (event.submitter?.value === "confirm") {
    event.preventDefault();
    archiveSelectedProjects();
  }
});

if (isDefective()) console.error("P0.4 controlled defect: runtime console error");

if (requestedState === "loading") {
  setState("loading");
  window.setTimeout(() => setState("ready"), 450);
} else if (requestedState === "error" || requestedState === "empty") {
  setState(requestedState);
} else {
  setState("ready");
}
