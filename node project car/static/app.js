const form = document.querySelector("#price-form");
const pickupInput = document.querySelector("#pickup");
const dropoffInput = document.querySelector("#dropoff");
const swapButton = document.querySelector("#swap-locations");
const submitButton = document.querySelector("#submit-button");
const buttonLabel = submitButton?.querySelector(".button-label");
const formMessage = document.querySelector("#form-message");

swapButton?.addEventListener("click", () => {
  const pickup = pickupInput.value;
  pickupInput.value = dropoffInput.value;
  dropoffInput.value = pickup;
  pickupInput.focus();
});

form?.addEventListener("submit", () => {
  if (!form.checkValidity()) return;

  submitButton.disabled = true;
  submitButton.classList.add("is-loading");
  submitButton.setAttribute("aria-busy", "true");
  buttonLabel.textContent = "Finding your route...";

  if (formMessage) {
    formMessage.textContent = "Finding the best route for your journey...";
    formMessage.classList.add("is-visible");
  }
});
