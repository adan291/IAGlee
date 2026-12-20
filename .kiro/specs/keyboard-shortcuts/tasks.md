# Plan de Implementación: Keyboard Shortcuts

## Resumen

Implementar atajos de teclado globales y contextuales, panel de ayuda, y mejoras de accesibilidad. 100% frontend.

## Tareas

- [ ] 1. Crear hook `useKeyboardShortcuts.js`
  - [ ] 1.1 Implementar gestor de atajos
    - Escuchar keydown en document
    - Soportar teclas simples y secuencias de 2 teclas (g+m) con timeout 500ms
    - Ignorar cuando foco en input/textarea/select
    - Filtrar por contexto activo + global
    - _Requisitos: 1.1, 1.2, 1.3_

  - [ ]* 1.2 Test de propiedad: no disparo en inputs (P1)
    - **Valida: Requisito 1.2**

  - [ ]* 1.3 Test de propiedad: solo contexto activo (P2)
    - **Valida: Requisito 1.1**

  - [ ]* 1.4 Test de propiedad: secuencias requieren ambas teclas (P3)
    - **Valida: Requisito 1.1**

- [ ] 2. Crear componente `ShortcutsHelpModal.jsx`
  - Modal con atajos agrupados por contexto: Global, Gmail, Drive, Agentes
  - Teclas estilizadas como badges
  - Se abre con `?`, se cierra con Escape
  - _Requisitos: 4.1, 4.2, 4.3, 4.4_

- [ ] 3. Integrar atajos globales en `App.jsx`
  - G+M → Gmail, G+D → Drive, G+A → Agentes
  - `/` o Ctrl+K → enfocar búsqueda
  - `?` → abrir ayuda
  - Escape → cerrar modal activo
  - _Requisitos: 1.1, 1.3_

- [ ] 4. Integrar atajos en `GmailPanel.jsx`
  - [ ] 4.1 Añadir estado `selectedIndex` para selección por teclado
    - J/K para navegar, O/Enter para abrir, E para archivar, # para eliminar
    - Indicador visual del correo seleccionado
    - _Requisitos: 2.1, 2.2_

  - [ ]* 4.2 Test de propiedad: selectedIndex en rango (P4)
    - **Valida: Requisito 2.1**

- [ ] 5. Integrar atajos en `DrivePanel.jsx`
  - J/K para navegar, O/Enter para abrir, # para eliminar, V para toggle vista
  - Indicador visual del archivo seleccionado
  - _Requisitos: 3.1, 3.2_

- [ ] 6. Mejorar accesibilidad
  - [ ] 6.1 Focus visible en todos los elementos interactivos
    - Outline claro en :focus-visible
    - _Requisitos: 5.1_

  - [ ] 6.2 Aria-labels en botones con solo icono/emoji
    - Revisar todos los botones de la app
    - _Requisitos: 5.2_

  - [ ] 6.3 Focus trap en modales (ConfirmDialog, ShortcutsHelpModal)
    - Focus al primer botón al abrir, trap dentro del modal
    - _Requisitos: 5.3_

  - [ ] 6.4 Aria-live regions para cambios de pestaña
    - Anunciar cambio de tab y acciones importantes
    - _Requisitos: 5.4_

- [ ] 7. Añadir estilos en `styles.css`
  - Focus visible, keyboard-selected, badges de teclas, modal de ayuda

- [ ] 8. Checkpoint final — Verificar integración completa

## Notas

- Tareas con `*` son opcionales para MVP
- 100% frontend, sin cambios en backend
- Los atajos siguen convenciones de Gmail web donde sea posible
