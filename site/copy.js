// SPDX-License-Identifier: AGPL-3.0-only
"use strict";

const button = document.querySelector("[data-copy]");
if (button) {
  const command = document.getElementById("command");
  button.hidden = false;
  button.textContent = button.dataset.copy;
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(command.textContent);
      button.textContent = button.dataset.copied;
    } catch {
      window.getSelection().selectAllChildren(command);
      button.textContent = button.dataset.manual;
    }
    setTimeout(() => { button.textContent = button.dataset.copy; }, 2200);
  });
}
