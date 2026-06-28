(() => {
  const shell = document.querySelector(".app-shell");
  const toggle = document.querySelector(".sidebar-toggle");
  setupPasswordToggles();
  setupRichTextEditors();
  if (!shell || !toggle) return;

  const collapsedClass = "sidebar-collapsed";
  if (localStorage.getItem("bisoft-sidebar") === "collapsed") {
    shell.classList.add(collapsedClass);
  }

  function syncToggle() {
    const collapsed = shell.classList.contains(collapsedClass);
    toggle.textContent = collapsed ? "›" : "‹";
    toggle.setAttribute("aria-label", collapsed ? "Show sidebar" : "Hide sidebar");
  }

  toggle.addEventListener("click", () => {
    shell.classList.toggle(collapsedClass);
    localStorage.setItem("bisoft-sidebar", shell.classList.contains(collapsedClass) ? "collapsed" : "open");
    syncToggle();
  });

  syncToggle();

  function setupPasswordToggles() {
    document.querySelectorAll('input[type="password"]').forEach(input => {
      if (input.closest(".password-toggle-wrap")) return;
      const wrapper = document.createElement("span");
      wrapper.className = "password-toggle-wrap";
      input.parentNode.insertBefore(wrapper, input);
      wrapper.appendChild(input);

      const button = document.createElement("button");
      button.type = "button";
      button.className = "password-toggle";
      button.setAttribute("aria-label", "Show password");
      button.title = "Show password";
      button.dataset.visible = "false";
      wrapper.appendChild(button);

      button.addEventListener("click", () => {
        const isHidden = input.type === "password";
        input.type = isHidden ? "text" : "password";
        button.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
        button.title = isHidden ? "Hide password" : "Show password";
        button.dataset.visible = isHidden ? "true" : "false";
        input.focus();
      });
    });
  }

  function setupRichTextEditors(root = document) {
    root.querySelectorAll("textarea[data-rich-text='true']").forEach(textarea => {
      if (textarea.dataset.richTextReady === "true") return;
      textarea.dataset.richTextReady = "true";
      textarea.hidden = true;

      const wrapper = document.createElement("div");
      wrapper.className = "rich-editor";
      const toolbar = document.createElement("div");
      toolbar.className = "rich-editor-toolbar";
      const editor = document.createElement("div");
      editor.className = "rich-editor-surface";
      editor.contentEditable = "true";
      editor.innerHTML = textarea.value || "";
      editor.setAttribute("role", "textbox");
      editor.setAttribute("aria-multiline", "true");

      [
        ["bold", "B", "Bold"],
        ["italic", "I", "Italic"],
        ["underline", "U", "Underline"],
        ["insertUnorderedList", "•", "Bullet list"],
        ["insertOrderedList", "1.", "Numbered list"],
        ["createLink", "Link", "Add link"],
        ["removeFormat", "Clear", "Clear formatting"]
      ].forEach(([command, label, title]) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.title = title;
        button.addEventListener("click", () => {
          if (command === "createLink") {
            const url = window.prompt("Enter link URL");
            if (url) document.execCommand(command, false, url);
          } else {
            document.execCommand(command, false, null);
          }
          textarea.value = editor.innerHTML;
          editor.focus();
        });
        toolbar.appendChild(button);
      });

      editor.addEventListener("input", () => {
        textarea.value = editor.innerHTML;
      });
      textarea.form?.addEventListener("submit", () => {
        textarea.value = editor.innerHTML;
      });

      textarea.parentNode.insertBefore(wrapper, textarea);
      wrapper.appendChild(toolbar);
      wrapper.appendChild(editor);
      wrapper.appendChild(textarea);
    });
  }

  window.setupRichTextEditors = setupRichTextEditors;
})();
