document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll('input[name$="profile_picture"]').forEach(profilePicture => {
    const pictureField = profilePicture.closest(".field");
    if (!pictureField) return;
    const maxSize = Number(profilePicture.dataset.maxFileSize || 0);
    const fileMessage = document.createElement("span");
    fileMessage.className = "field-error file-size-error";
    fileMessage.hidden = true;
    pictureField.appendChild(fileMessage);

    profilePicture.addEventListener("change", () => {
      const file = profilePicture.files[0];
      pictureField.classList.remove("field-invalid");
      fileMessage.hidden = true;
      fileMessage.textContent = "";

      if (file && maxSize && file.size > maxSize) {
        profilePicture.value = "";
        pictureField.classList.add("field-invalid");
        fileMessage.hidden = false;
        fileMessage.textContent = "Profile picture cannot be more than 5 MB.";
      }
    });
  });

  const form = document.querySelector("[data-password-match-form]");
  if (!form) return;

  const password = form.querySelector('input[name$="password1"]');
  const confirmation = form.querySelector('input[name$="password2"]');
  const message = form.querySelector("[data-password-match-message]");
  if (!password || !confirmation || !message) return;

  const passwordField = password.closest(".field");
  const confirmationField = confirmation.closest(".field");

  const setMatchState = () => {
    passwordField.classList.remove("field-valid");
    confirmationField.classList.remove("field-valid");
    message.classList.remove("is-match", "is-mismatch");

    if (!password.value || !confirmation.value) {
      message.textContent = "";
      return;
    }

    if (password.value === confirmation.value) {
      passwordField.classList.add("field-valid");
      confirmationField.classList.add("field-valid");
      message.classList.add("is-match");
      message.textContent = "Passwords match.";
      return;
    }

    message.classList.add("is-mismatch");
    message.textContent = "Passwords do not match.";
  };

  password.addEventListener("input", setMatchState);
  confirmation.addEventListener("input", setMatchState);
  setMatchState();
});
