(() => {
  const board = document.getElementById("kanban-board");
  if (!board) return;

  const modal = document.getElementById("task-modal");
  let dragged = null;
  let sourceBody = null;
  let draggedRecently = false;

  function openTaskModal(card) {
    if (!modal) return;
    const detailSource = card.querySelector(".task-full-detail-data");
    const detailTarget = document.getElementById("task-modal-full-detail");
    if (detailTarget) detailTarget.innerHTML = detailSource ? detailSource.innerHTML : "";
    if (window.setupRichTextEditors && detailTarget) window.setupRichTextEditors(detailTarget);
    modal.hidden = false;
    document.body.classList.add("modal-open");
  }

  function closeTaskModal() {
    if (!modal) return;
    modal.hidden = true;
    document.body.classList.remove("modal-open");
  }

  document.querySelectorAll(".task-card").forEach(card => {
    card.addEventListener("click", event => {
      if (draggedRecently) return;
      if (card.classList.contains("dragging")) return;
      if (event.target.closest("a")) return;
      openTaskModal(card);
    });
  });

  document.querySelectorAll("[data-close-task-modal]").forEach(control => {
    control.addEventListener("click", closeTaskModal);
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") closeTaskModal();
  });

  if (board.dataset.canMove !== "true") return;

  function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(";").shift();
  }

  document.querySelectorAll(".task-card").forEach(card => {
    if (card.getAttribute("draggable") !== "true") return;
    card.addEventListener("dragstart", event => {
      dragged = card;
      sourceBody = card.parentElement;
      draggedRecently = true;
      card.classList.add("dragging");
      event.dataTransfer.effectAllowed = "move";
    });
    card.addEventListener("dragend", () => {
      card.classList.remove("dragging");
      document.querySelectorAll(".kanban-column").forEach(c => c.classList.remove("drag-over"));
      dragged = null;
      window.setTimeout(() => {
        draggedRecently = false;
      }, 120);
    });
  });

  document.querySelectorAll(".kanban-column").forEach(column => {
    column.addEventListener("dragover", event => {
      event.preventDefault();
      if (!dragged || dragged.dataset.taskType !== column.dataset.taskType) return;
      column.classList.add("drag-over");
    });
    column.addEventListener("dragleave", () => column.classList.remove("drag-over"));
    column.addEventListener("drop", async event => {
      event.preventDefault();
      column.classList.remove("drag-over");
      if (!dragged || dragged.dataset.taskType !== column.dataset.taskType) return;
      const targetBody = column.querySelector(".task-column-body");
      targetBody.appendChild(dragged);
      const orderedIds = [...targetBody.querySelectorAll(".task-card")].map(el => Number(el.dataset.taskId));
      try {
        const response = await fetch(board.dataset.moveUrl, {
          method: "POST",
          headers: {"Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken")},
          body: JSON.stringify({
            task_id: Number(dragged.dataset.taskId),
            plan_id: Number(board.dataset.planId),
            status: column.dataset.status,
            order: orderedIds.length - 1,
            ordered_ids: orderedIds
          })
        });
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || "Move failed");
        updateCounts();
      } catch (error) {
        alert(error.message);
        if (sourceBody) sourceBody.appendChild(dragged);
      }
    });
  });

  function updateCounts() {
    document.querySelectorAll(".kanban-column").forEach(column => {
      column.querySelector(".task-count").textContent = column.querySelectorAll(".task-card").length;
    });
  }
})();
