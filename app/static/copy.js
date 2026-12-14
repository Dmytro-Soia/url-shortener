// Boutons "Copier" : copient l'adresse du lien (attribut data-url) dans le presse-papiers.
// navigator.clipboard ne marche qu'en https ou sur localhost.
document.querySelectorAll("button.copy").forEach(function (button) {
  button.addEventListener("click", function () {
    navigator.clipboard.writeText(button.dataset.url)
      .then(function () { button.textContent = "Copié !"; })
      .catch(function () { button.textContent = "Erreur"; });
    setTimeout(function () { button.textContent = "Copier"; }, 2000);
  });
});
