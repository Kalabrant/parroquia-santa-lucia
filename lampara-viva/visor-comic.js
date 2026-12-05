/* Visor del cómic «Lámpara viva».
   Pasa las páginas con animación de hoja, y deja ampliar para leer los bocadillos:
   pellizco con dos dedos, doble toque/doble clic, botones + y −, o Ctrl + rueda.
   Recuerda la última página leída. Sin dependencias. */
(function () {
    'use strict';

    var escenario = document.getElementById('lv-escenario');
    if (!escenario) return;

    var visor = escenario.closest('.lv-visor');
    var hoja = escenario.querySelector('.lv-hoja');
    var img = hoja.querySelector('img');
    var total = parseInt(escenario.dataset.paginas, 10);
    var prefijo = escenario.dataset.prefijo;          // p. ej. "comic/pagina-"
    var CLAVE = 'lv-comic-pagina';
    var ZOOM_MAX = 4;

    var btnAnt = visor.querySelectorAll('[data-lv="anterior"]');
    var btnSig = visor.querySelectorAll('[data-lv="siguiente"]');
    var contador = visor.querySelector('.lv-contador');
    var btnMas = visor.querySelector('[data-lv="mas"]');
    var btnMenos = visor.querySelector('[data-lv="menos"]');
    var btnPantalla = visor.querySelector('[data-lv="pantalla"]');

    var pagina = 1;
    var zoom = 1, tx = 0, ty = 0;
    var girando = false;

    function src(n) { return prefijo + (n < 10 ? '0' : '') + n + '.webp'; }

    function precargar(n) {
        if (n >= 1 && n <= total) { var i = new Image(); i.src = src(n); }
    }

    /* ── Zoom y desplazamiento ─────────────────────────────── */
    function limitar() {
        var w = escenario.clientWidth, h = escenario.clientHeight;
        tx = Math.min(0, Math.max(w - w * zoom, tx));
        ty = Math.min(0, Math.max(h - h * zoom, ty));
    }

    function aplicar() {
        limitar();
        hoja.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + zoom + ')';
        escenario.classList.toggle('lv-con-zoom', zoom > 1.01);
        btnMenos.disabled = zoom <= 1.01;
        btnMas.disabled = zoom >= ZOOM_MAX - 0.01;
    }

    // Amplía o reduce manteniendo fijo el punto (px, py) del escenario
    function zoomEn(nuevo, px, py) {
        nuevo = Math.min(ZOOM_MAX, Math.max(1, nuevo));
        tx = px - (px - tx) * (nuevo / zoom);
        ty = py - (py - ty) * (nuevo / zoom);
        zoom = nuevo;
        if (zoom <= 1.01) { zoom = 1; tx = 0; ty = 0; }
        aplicar();
    }

    function centro() { return [escenario.clientWidth / 2, escenario.clientHeight / 2]; }
    function restablecer() { zoom = 1; tx = 0; ty = 0; aplicar(); }

    function punto(e) {
        var r = escenario.getBoundingClientRect();
        return [e.clientX - r.left, e.clientY - r.top];
    }

    function alternarZoom(px, py) {
        if (zoom > 1.01) restablecer();
        else zoomEn(2.5, px, py);
    }

    /* ── Páginas ───────────────────────────────────────────── */
    function mostrar(n, direccion) {
        n = Math.min(total, Math.max(1, n));
        if (n === pagina && img.getAttribute('src')) return;

        if (direccion && !girando) {
            girando = true;
            var volteo = document.createElement('div');
            volteo.className = 'lv-volteo';
            var copia = document.createElement('img');
            copia.src = img.src; copia.alt = '';
            volteo.appendChild(copia);
            escenario.appendChild(volteo);
            void volteo.offsetWidth;                    // arranca la animación
            volteo.classList.add(direccion > 0 ? 'lv-adelante' : 'lv-atras');
            var fin = function () { volteo.remove(); girando = false; };
            volteo.addEventListener('animationend', fin, { once: true });
            setTimeout(fin, 900);                       // por si el navegador no avisa
        }

        pagina = n;
        restablecer();
        img.src = src(n);
        img.alt = 'Página ' + n + ' de ' + total + ' del cómic Lámpara viva';
        contador.textContent = n + ' / ' + total;
        btnAnt.forEach(function (b) { b.disabled = n <= 1; });
        btnSig.forEach(function (b) { b.disabled = n >= total; });
        precargar(n + 1); precargar(n - 1);

        try { localStorage.setItem(CLAVE, String(n)); } catch (e) { /* modo privado */ }
        if (history.replaceState) history.replaceState(null, '', '#p' + n);
    }

    function siguiente() { if (!girando && pagina < total) mostrar(pagina + 1, 1); }
    function anterior() { if (!girando && pagina > 1) mostrar(pagina - 1, -1); }

    btnAnt.forEach(function (b) { b.addEventListener('click', anterior); });
    btnSig.forEach(function (b) { b.addEventListener('click', siguiente); });
    btnMas.addEventListener('click', function () { var c = centro(); zoomEn(zoom + 0.75, c[0], c[1]); });
    btnMenos.addEventListener('click', function () { var c = centro(); zoomEn(zoom - 0.75, c[0], c[1]); });

    /* ── Gestos: pellizco, arrastre, deslizar y doble toque ── */
    var punteros = {};
    var pellizco = null;      // { dist, zoom }
    var arrastre = null;      // { x, y, tx, ty, inicioX, inicioY, t }
    var ultimoToque = { t: 0, x: 0, y: 0 };
    var ultimoTipo = 'mouse';   // el doble toque táctil lo gestionamos nosotros, no dblclick

    function lista() { return Object.keys(punteros).map(function (k) { return punteros[k]; }); }
    function distancia(a, b) { return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY); }

    escenario.addEventListener('pointerdown', function (e) {
        if (e.target.closest('button')) return;
        ultimoTipo = e.pointerType;
        punteros[e.pointerId] = e;
        escenario.setPointerCapture(e.pointerId);
        var p = lista();
        if (p.length === 2) {
            pellizco = { dist: distancia(p[0], p[1]), zoom: zoom };
            arrastre = null;
        } else if (p.length === 1) {
            arrastre = { x: e.clientX, y: e.clientY, tx: tx, ty: ty, inicioX: e.clientX, inicioY: e.clientY, t: Date.now() };
            if (zoom > 1.01) escenario.classList.add('lv-arrastrando');
        }
    });

    escenario.addEventListener('pointermove', function (e) {
        if (!punteros[e.pointerId]) return;
        punteros[e.pointerId] = e;
        var p = lista();
        if (p.length === 2 && pellizco) {
            var r = escenario.getBoundingClientRect();
            var mx = (p[0].clientX + p[1].clientX) / 2 - r.left;
            var my = (p[0].clientY + p[1].clientY) / 2 - r.top;
            zoomEn(pellizco.zoom * distancia(p[0], p[1]) / pellizco.dist, mx, my);
        } else if (p.length === 1 && arrastre && zoom > 1.01) {
            tx = arrastre.tx + (e.clientX - arrastre.x);
            ty = arrastre.ty + (e.clientY - arrastre.y);
            aplicar();
        }
    });

    function soltar(e) {
        if (!punteros[e.pointerId]) return;
        delete punteros[e.pointerId];
        escenario.classList.remove('lv-arrastrando');
        var quedan = lista().length;
        if (quedan < 2) pellizco = null;

        if (quedan === 0 && arrastre) {
            var dx = e.clientX - arrastre.inicioX, dy = e.clientY - arrastre.inicioY;
            var rapido = Date.now() - arrastre.t < 600;
            // Deslizar para pasar página (solo sin zoom)
            if (zoom <= 1.01 && rapido && Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.3) {
                if (dx < 0) siguiente(); else anterior();
            } else if (e.pointerType !== 'mouse' && Math.abs(dx) < 10 && Math.abs(dy) < 10) {
                // Doble toque en pantallas táctiles
                var ahora = Date.now();
                if (ahora - ultimoToque.t < 320 && Math.hypot(e.clientX - ultimoToque.x, e.clientY - ultimoToque.y) < 40) {
                    var pt = punto(e); alternarZoom(pt[0], pt[1]);
                    ultimoToque.t = 0;
                } else {
                    ultimoToque = { t: ahora, x: e.clientX, y: e.clientY };
                }
            }
            arrastre = null;
        }
    }
    escenario.addEventListener('pointerup', soltar);
    escenario.addEventListener('pointercancel', soltar);

    escenario.addEventListener('dblclick', function (e) {
        if (e.target.closest('button') || ultimoTipo !== 'mouse') return;
        var pt = punto(e); alternarZoom(pt[0], pt[1]);
    });

    // Ctrl + rueda (y el pellizco del trackpad, que llega así)
    escenario.addEventListener('wheel', function (e) {
        if (!e.ctrlKey) return;
        e.preventDefault();
        var pt = punto(e);
        zoomEn(zoom * Math.exp(-e.deltaY * 0.01), pt[0], pt[1]);
    }, { passive: false });

    /* ── Teclado ───────────────────────────────────────────── */
    document.addEventListener('keydown', function (e) {
        if (e.target.closest('input, textarea, select, [contenteditable]')) return;
        if (e.key === 'ArrowRight') { siguiente(); e.preventDefault(); }
        else if (e.key === 'ArrowLeft') { anterior(); e.preventDefault(); }
        else if (e.key === '+' || e.key === '=') { var c = centro(); zoomEn(zoom + 0.75, c[0], c[1]); }
        else if (e.key === '-') { var d = centro(); zoomEn(zoom - 0.75, d[0], d[1]); }
        else if (e.key === 'Escape' && zoom > 1.01) restablecer();
    });

    /* ── Pantalla completa ─────────────────────────────────── */
    if (btnPantalla) {
        if (!visor.requestFullscreen) {
            btnPantalla.hidden = true;               // iPhone no la permite en elementos
        } else {
            btnPantalla.addEventListener('click', function () {
                if (document.fullscreenElement) document.exitFullscreen();
                else visor.requestFullscreen().catch(function () {});
            });
            document.addEventListener('fullscreenchange', function () {
                btnPantalla.setAttribute('aria-pressed', document.fullscreenElement ? 'true' : 'false');
                restablecer();
            });
        }
    }

    window.addEventListener('resize', aplicar);

    /* ── Arranque: #p5 en la URL, o donde se quedó ─────────── */
    var inicial = 1;
    var m = location.hash.match(/^#p(\d+)$/);
    if (m) inicial = parseInt(m[1], 10);
    else {
        try { inicial = parseInt(localStorage.getItem(CLAVE), 10) || 1; } catch (e) { inicial = 1; }
    }
    img.removeAttribute('src');
    mostrar(inicial, 0);
})();
