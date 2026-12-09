# Entity Relationship Diagram

![ERD](erd.svg)

```mermaid
erDiagram
    USERS ||--o{ POLLS : "authors"
    USERS ||--o{ VOTES : "casts"
    POLLS ||--|{ OPTIONS : "has 2-5"
    POLLS ||--o{ VOTES : "receives"
    OPTIONS ||--o{ VOTES : "is chosen in"

    USERS {
        int id PK
        varchar(50) username UK
        varchar(255) email UK
        varchar(255) password_hash "Argon2"
        timestamptz created_at
    }

    POLLS {
        int id PK
        int author_id FK "-> users.id, RESTRICT"
        varchar(200) title "CHECK 3-200 chars"
        varchar(1000) description "nullable, CHECK <= 1000"
        boolean is_closed "default false"
        timestamptz closes_at "nullable"
        timestamptz created_at
        timestamptz updated_at
    }

    OPTIONS {
        int id PK
        int poll_id FK "-> polls.id, ON DELETE CASCADE"
        varchar(200) text "CHECK 1-200 chars"
        int position "CHECK >= 0"
    }

    VOTES {
        int id PK
        int user_id FK "-> users.id"
        int poll_id FK "-> polls.id, ON DELETE RESTRICT"
        int option_id FK "(option_id, poll_id) -> options(id, poll_id)"
        timestamptz created_at
    }
```

## Constraints and indexes

| Table | Constraint / index | Purpose |
|---|---|---|
| users | `uq_users_username`, `uq_users_email` | Unique login name and email |
| polls | `ck_polls_title_length`, `ck_polls_description_length` | Length rules also hold in the database |
| polls | `ix_polls_author_id`, `ix_polls_created_at` | "My polls" filter and newest-first ordering |
| options | `uq_options_poll_id_text` | Option texts are unique within a poll |
| options | `uq_options_id_poll_id` | Target of the composite foreign key from `votes` |
| options | `fk_options_poll_id_polls` ON DELETE CASCADE | Deleting a poll deletes its options |
| options | `ix_options_poll_id` | Load a poll's options quickly |
| votes | `uq_votes_user_id_poll_id` | **One vote per user per poll** (also makes concurrent double votes impossible) |
| votes | `fk_votes_option_poll_options` (composite) | **The chosen option must belong to the voted poll** |
| votes | `fk_votes_poll_id_polls` ON DELETE RESTRICT | **A poll with votes cannot be deleted**, even with raw SQL |
| votes | `ix_votes_poll_id`, `ix_votes_option_id` | Fast vote counts and results |

The rule "2 to 5 options per poll" is enforced by the Pydantic schemas and the service layer
(a count across rows cannot be expressed as a simple CHECK constraint).
