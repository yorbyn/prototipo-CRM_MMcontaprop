// Pantallas de correo: botones de variables y vista previa.
document.addEventListener("DOMContentLoaded", function () {
  var asunto = document.getElementById("id_asunto");
  var cuerpo = document.getElementById("id_cuerpo");
  var previa = document.getElementById("vista-previa");
  if (!asunto || !cuerpo || !previa) return;

  // --- Botones: agregan el dato donde está el cursor del último campo usado ---
  var destino = cuerpo;
  var usados = [];  // un campo en el que nadie ha hecho clic recibe el dato al final
  [asunto, cuerpo].forEach(function (campo) {
    campo.addEventListener("focus", function () {
      destino = campo;
      if (usados.indexOf(campo) === -1) usados.push(campo);
      document.getElementById("campo-destino").textContent = campo === asunto ? "Asunto" : "Mensaje";
    });
  });
  document.querySelectorAll("[data-insertar]").forEach(function (boton) {
    boton.addEventListener("click", function () {
      var fin = destino.value.length;
      var usado = usados.indexOf(destino) !== -1;
      destino.setRangeText(boton.dataset.insertar, usado ? destino.selectionStart : fin,
                           usado ? destino.selectionEnd : fin, "end");
      destino.focus();
      destino.dispatchEvent(new Event("input"));
    });
  });

  // --- Vista previa ---
  var valores = JSON.parse(document.getElementById("valores-correo").textContent);
  var contacto = document.getElementById("id_contacto");

  function valorDe(variable) {
    if (variable === "nombre" && contacto && contacto.value) return contacto.options[contacto.selectedIndex].text;
    return valores[variable];
  }

  // Escribe el texto en la vista previa. Se usa textContent: lo que se escribe nunca se interpreta como HTML.
  function mostrar(campo, caja, sinDato) {
    caja.textContent = "";
    campo.value.split(/(\{[\p{L}\p{N}_]+\})/u).forEach(function (parte, i) {
      if (i % 2 === 0) { caja.appendChild(document.createTextNode(parte)); return; }
      var variable = parte.slice(1, -1);
      var valor = valorDe(variable);
      var marca = document.createElement("span");
      marca.className = "dato";
      if (valor) {
        marca.textContent = valor;
      } else if (variable === "nombre" && previa.dataset.nombrePendiente) {
        marca.textContent = previa.dataset.nombrePendiente;
      } else {
        marca.textContent = parte;
        marca.className = "dato falta";
        if (sinDato.indexOf(parte) === -1) sinDato.push(parte);
      }
      caja.appendChild(marca);
    });
    if (!campo.value.trim()) {
      var vacio = document.createElement("span");
      vacio.className = "text-secondary";
      vacio.textContent = campo === asunto ? "(sin asunto)" : "El mensaje aparecerá aquí mientras lo escribes.";
      caja.textContent = "";
      caja.appendChild(vacio);
    }
  }

  function actualizar() {
    var sinDato = [];
    mostrar(asunto, previa.querySelector('[data-previa="asunto"]'), sinDato);
    mostrar(cuerpo, previa.querySelector('[data-previa="cuerpo"]'), sinDato);
    var aviso = previa.querySelector('[data-previa="aviso"]');
    aviso.classList.toggle("d-none", sinDato.length === 0);
    aviso.textContent = "Sin dato o mal escritas: " + sinDato.join(", ") + ". Corrígelas o bórralas antes de continuar.";
  }
  asunto.addEventListener("input", actualizar);
  cuerpo.addEventListener("input", actualizar);
  if (contacto) contacto.addEventListener("change", actualizar);
  actualizar();

  // Elegir otra plantilla reemplaza el texto: se pregunta si ya se había escrito algo.
  var elegir = document.getElementById("elegir-plantilla");
  if (elegir) {
    elegir.addEventListener("submit", function (e) {
      var cambiado = asunto.value !== asunto.defaultValue || cuerpo.value !== cuerpo.defaultValue;
      if (cambiado && !window.confirm("Se reemplazará lo que escribiste. ¿Usar la plantilla?")) e.preventDefault();
    });
  }
});
