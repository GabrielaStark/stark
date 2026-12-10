# Requirements: Agenda de citas del consultorio

## Introduction

Portal web interno para que el personal de un consultorio dental agende citas y consulte notas clínicas de pacientes.

## Requirements

### Requirement 1

**User Story:** Como recepcionista, quiero iniciar sesión con correo y contraseña, para entrar al portal.

#### Acceptance Criteria

1. WHEN a user submits a valid email and password THE SYSTEM SHALL create a session and show the agenda.
2. IF the email or password is invalid THEN THE SYSTEM SHALL reject the login with a generic error.

### Requirement 2

**User Story:** Como recepcionista, quiero registrar pacientes con nombre, CURP, teléfono y fecha de nacimiento, para agendarlos.

#### Acceptance Criteria

1. WHEN a receptionist submits a patient form with all required fields THE SYSTEM SHALL store the patient.
2. IF a required field is missing THEN THE SYSTEM SHALL reject the form indicating the missing field.

### Requirement 3

**User Story:** Como dentista, quiero escribir y leer las notas clínicas de mis pacientes, para dar seguimiento.

#### Acceptance Criteria

1. WHEN a dentist saves a clinical note for one of their patients THE SYSTEM SHALL store it linked to the patient and the dentist.
2. WHILE a user has the receptionist role THE SYSTEM SHALL NOT show clinical notes.

## Non-Functional Requirements

- NFR 1: Las notas clínicas se conservan 5 años.

## Out of Scope

- Pagos, recordatorios por SMS, app móvil.

## Glossary

- CURP: Clave Única de Registro de Población.
