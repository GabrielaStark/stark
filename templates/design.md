<!--
TEMPLATE: design.md — esqueleto de referencia.
FUENTE ÚNICA de estructura, reglas y checklist: skills/sdd-design/SKILL.md (en el plugin stark)
Este artefacto lo GENERA el agente disenador-arquitecto desde el skill;
este archivo solo muestra la forma del artefacto de un vistazo.
-->

# Design: [Nombre del feature o sistema]

> Estado: PENDIENTE  <!-- al aprobar, el gate corre sello.py: estampa "Aprobado por..." aquí y genera el receipt (sha256) en docs/.stark/receipts/ -->

## 1. Overview

```yaml
delivery_strategy: vertical   # vertical (default) | layered (solo justificado)
```

## 2. Architecture

### Componentes

## 3. Data Model

<!-- Si hay campos sensibles, cierra con "### Criptografía": uso · algoritmo o
protocolo · quién lo provee, y la línea de confidencialidad a largo plazo. -->

## 4. Interface Contracts

## 5. Technical Decisions (ADRs)

### ADR-001: [Título de la decisión]

## 6. Critical Flows

## 7. Error & Edge Case Strategy

## 8. Testing Strategy

## 9. Traceability

| Requirement | EARS Criterion | Component | Test |
| ----------- | -------------- | --------- | ---- |
