// Interacciones puntuales (sin frameworks).
document.addEventListener("DOMContentLoaded", function () {
  // Región y comuna: la lista de comunas muestra solo las de la región elegida.
  // Se guarda una copia de los grupos (uno por región) y se muestran solo las comunas de la elegida, sin el título del grupo.
  document.querySelectorAll("select[data-comunas]").forEach(function (region) {
    var comuna = region.form && region.form.querySelector('select[name$="comuna"]');
    if (!comuna) return;
    var grupos = Array.prototype.map.call(comuna.querySelectorAll("optgroup"), function (g) { return g.cloneNode(true); });
    var filtrar = function () {
      var elegida = comuna.value;
      var nombreRegion = region.value ? region.options[region.selectedIndex].text : "";
      comuna.innerHTML = "";
      comuna.add(new Option(nombreRegion ? "Elige una comuna" : "Primero elige una región", ""));
      grupos.forEach(function (g) {
        if (g.label === nombreRegion) Array.prototype.forEach.call(g.children, function (o) { comuna.appendChild(o.cloneNode(true)); });
      });
      comuna.value = elegida;
      if (comuna.value !== elegida) comuna.value = "";
      comuna.disabled = !nombreRegion;
    };
    region.addEventListener("change", filtrar);
    filtrar();
  });

  // Menú lateral: el botón lo oculta o lo abre y se recuerda la elección en este navegador.
  var btnMenu = document.getElementById("btn-menu");
  if (btnMenu) {
    var pintar = function () {
      btnMenu.setAttribute("aria-expanded", document.body.classList.contains("menu-oculto") ? "false" : "true");
    };
    btnMenu.addEventListener("click", function () {
      var oculto = document.body.classList.toggle("menu-oculto");
      try { localStorage.setItem("crm-menu", oculto ? "oculto" : "abierto"); } catch (e) {}
      pintar();
    });
    pintar();
  }

  // Confirmación antes de acciones destructivas: <form data-confirmar="¿Seguro?">
  document.querySelectorAll("form[data-confirmar]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm(form.dataset.confirmar)) e.preventDefault();
    });
  });

  // Formulario de propiedad: mostrar "modalidad de arriendo" solo si la operación es arriendo.
  var operacion = document.getElementById("id_operacion");
  var modalidad = document.getElementById("id_modalidad_arriendo");
  if (operacion && modalidad) {
    // Contenedor del campo que crea crispy-forms (etiqueta + campo + ayuda).
    var bloque = document.getElementById("div_id_modalidad_arriendo");
    var actualizar = function () {
      var esArriendo = operacion.value === "arriendo";
      if (bloque) bloque.style.display = esArriendo ? "" : "none";
      if (!esArriendo) modalidad.value = "";
    };
    operacion.addEventListener("change", actualizar);
    actualizar();
  }

  // Validación en el navegador (la validación definitiva siempre ocurre en el servidor).
  document.querySelectorAll("form.validar").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!form.checkValidity()) { e.preventDefault(); e.stopPropagation(); }
      form.classList.add("was-validated");
    });
  });
});
