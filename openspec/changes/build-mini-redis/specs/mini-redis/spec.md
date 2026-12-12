## Purpose

로컬 명령줄에서 문자열을 저장하고 조회한다. 사용자가 메모리 제한과 만료 시각을 직접 지정해 어떤 키가 왜 사라졌는지 확인할 수 있다.

## ADDED Requirements

### Requirement: Three independent data structures
The program SHALL implement a doubly linked list, a chained hash map and a minimum heap in separate modules without built-in mappings, sets or collections.

#### Scenario: Node operations
- **WHEN** either end is inserted or removed, or a known node is moved to the front or removed
- **THEN** the operation is constant-time and prev, next and data remain consistent for the surviving nodes

#### Scenario: Collisions and growth
- **WHEN** distinct string keys collide or the load factor exceeds 0.75
- **THEN** a custom hash and chains distinguish the keys, capacity doubles above the threshold, and only new keys increase size

#### Scenario: Deadlines
- **WHEN** pairs of expiration times and keys are inserted out of order, including ties
- **THEN** peek and pop expose the minimum and successive pops return ordered pairs

### Requirement: String commands
The CLI SHALL accept SET, GET, DEL, EXISTS, DBSIZE and KEYS and report only live keys.

#### Scenario: Basic lifecycle
- **WHEN** SET stores a quoted value and GET reads the same key
- **THEN** the replies are OK and the quoted string, and EXISTS and DBSIZE report integer 1

#### Scenario: Removal
- **WHEN** DEL removes the only key, then DEL and GET are repeated
- **THEN** the first removal returns integer 1, the next returns integer 0, GET returns (nil) and KEYS returns (empty array)

#### Scenario: Enumeration
- **WHEN** at least two keys are present
- **THEN** KEYS prints each key exactly once, quoted on a numbered line in unspecified order

### Requirement: Byte budget and least recent use
The store SHALL count only UTF-8 key and value bytes and accept CONFIG SET maxmemory with a nonnegative integer, where zero is unlimited. INFO memory SHALL show used_memory, maxmemory and evicted_keys.

#### Scenario: Eviction
- **WHEN** a successful SET or a reduced nonzero limit requires more space
- **THEN** the least recently accessed live keys are evicted until within budget; only successful SET and GET refresh recency, and only budget evictions increment evicted_keys

#### Scenario: Oversized replacement
- **WHEN** a single entry would exceed a positive limit
- **THEN** return (error) OOM command not allowed when used_memory > 'maxmemory' without displacing live entries, modifying the old value or TTL, or changing recency

### Requirement: Expiration
The store SHALL support EXPIRE and TTL, remove all due keys before observation and discard obsolete timers on overwrites or deletions.

#### Scenario: Missing and persistent keys
- **WHEN** TTL checks an absent key and a persistent key, then EXPIRE names an absent key
- **THEN** the integer replies are -2, -1 and 0 respectively

#### Scenario: Deadline reached
- **WHEN** EXPIRE succeeds for a positive number of seconds
- **THEN** it returns integer 1, TTL reports remaining whole seconds before the deadline and at the deadline the key is absent without a budget eviction

#### Scenario: Cancellation
- **WHEN** EXPIRE is renewed, SET overwrites a key, or DEL is followed by reinsertion
- **THEN** the old deadline cannot remove the live entry; SET and reinsertion leave no timer

#### Scenario: Immediate expiration
- **WHEN** EXPIRE receives zero or a negative integer for a live key
- **THEN** it returns integer 1 and removes the key and all its tracking records immediately

### Requirement: Interactive session
The Python 3.8+ program SHALL display mini-redis>, accept space-free and double-quoted values, keep running after errors and exit on exit, quit or EOF. It SHALL NOT persist data or use a network.

#### Scenario: Invalid requests
- **WHEN** commands are unknown, have wrong arity, or specify invalid or out-of-range integers
- **THEN** report (error) ERR followed by the appropriate unknown command, wrong number of arguments or value is not an integer or out of range message; a subsequent valid command still works

#### Scenario: Isolation
- **WHEN** the program exits and is started again
- **THEN** the new session contains no keys
