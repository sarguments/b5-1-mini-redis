# Mini Redis · B5-1

터미널 한 세션에서 문자열을 저장하고, 사용 순서와 만료 시각에 따라 키가 사라지는 과정을 확인하는 프로그램이다. **Python 3.8 이상**만 필요하다. 서버를 띄우거나 파일을 읽고 쓰지 않는다. 종료하면 데이터가 사라진다. LRU는 공간이 부족할 때 가장 오래 사용하지 않은 키부터 지우는 방식이고, TTL은 키가 자동 삭제되기까지 남은 시간이다.

**시작점:** 저장소 루트에서 `python3 mini_redis.py`를 실행한다. 진입 파일은 [`mini_redis.py`](mini_redis.py)다.

**검증 상태:** 2026-12-16 테스트 32건이 통과했고, 아래 두 예제를 실제로 실행해 README에 적은 출력과 같은지 확인했다.

## 실행

저장소 루트에서 다음 명령을 실행한다.

```sh
python3 mini_redis.py
```

`mini-redis>` 뒤에 한 줄씩 입력한다. 명령 이름은 대소문자를 구분하지 않지만 키와 값은 구분한다. 공백이 있거나 빈 문자열이면 큰따옴표로 감싼다. 따옴표 안에서 `\"`는 큰따옴표, `\\`는 역슬래시다. `exit`, `quit`, 입력 종료(Ctrl+D)로 끝낸다.

### 예제: 30바이트에서 어떤 키가 사라질까?

```text
mini-redis> CONFIG SET maxmemory 30
OK
mini-redis> SET user:1 "Alice"
OK
mini-redis> SET user:2 "Bob"
OK
mini-redis> SET user:3 "Charlie"
OK
mini-redis> GET user:1
(nil)
mini-redis> INFO memory
used_memory:22
maxmemory:30
evicted_keys:1
mini-redis> KEYS
1. "user:2"
2. "user:3"
mini-redis> EXPIRE user:2 0
(integer) 1
mini-redis> TTL user:2
(integer) -2
mini-redis> EXISTS user:2
(integer) 0
mini-redis> DBSIZE
(integer) 1
mini-redis> DEL user:3
(integer) 1
mini-redis> KEYS
(empty array)
mini-redis> quit
```

키는 각각 6바이트다. 세 항목을 넣으면 각각 11, 9, 13바이트로 합계 33바이트다. 가장 오래 사용하지 않은 `user:1`을 지우면 **22바이트**가 남는다. 세 번째 SET 전에 `GET user:1`을 한 번 실행하면 대신 `user:2`가 사라져 24바이트가 남는다. 마지막의 즉시 만료와 직접 삭제는 제거 횟수를 늘리지 않는다.

### 예제: 덮어쓰기와 만료

```text
mini-redis> SET greeting "반가워요 친구들"
OK
mini-redis> EXPIRE greeting 60
(integer) 1
mini-redis> SET greeting "새 값"
OK
mini-redis> TTL greeting
(integer) -1
mini-redis> GET greeting
"새 값"
```

만료 전에 덮어쓰면 이전 예약은 취소된다. `EXPIRE greeting 3`을 다시 입력하고 3초 이상 지난 뒤 `GET greeting`을 실행하면 `(nil)`이다.

## 명령표

| 입력 | 응답 / 효과 |
| --- | --- |
| `SET key value` | `OK`. 성공한 덮어쓰기는 이전 만료를 취소한다. |
| `GET key` | `"값"` 또는 `(nil)`. 성공한 GET과 SET만 최근 사용 순서를 바꾼다. |
| `DEL key` | 지웠으면 `(integer) 1`, 없으면 `(integer) 0`. |
| `EXISTS key` | 존재하면 1, 없으면 0. 정수에는 `(integer)`가 붙는다. |
| `DBSIZE` | 만료되지 않은 키 수. |
| `KEYS` | 모든 키를 번호와 함께 나열한다. 순서는 보장하지 않으며, 비었으면 `(empty array)`. 패턴 인자는 없다. |
| `CONFIG SET maxmemory bytes` | 0은 무제한(기본값). 양수로 제한을 줄이면 초과분을 즉시 제거한다. |
| `INFO memory` | 현재 사용량, 제한, LRU 누적 제거 수. |
| `EXPIRE key seconds` | 있으면 1, 없으면 0. 0 이하는 즉시 삭제, 양수는 기존 예약을 대체한다. |
| `TTL key` | 없는 키는 -2, 기한이 없으면 -1, 아니면 남은 초를 내림한다. 1초 미만의 양수는 0이다. |

정수 입력은 부호를 허용한 64비트 범위의 십진수다. 메모리 제한은 음수를 거부한다. 다음 오류를 낸 뒤에도 계속 입력할 수 있다.

```text
mini-redis> CONFIG SET maxmemory abc
(error) ERR value is not an integer or out of range
mini-redis> GET
(error) ERR wrong number of arguments for 'GET' command
mini-redis> HELLO
(error) ERR unknown command 'HELLO'
mini-redis> CONFIG SET maxmemory 3
OK
mini-redis> SET k 가
(error) OOM command not allowed when used_memory > 'maxmemory'
```

## 자료구조와 정책

- [해시맵](hash_map.py): 키의 UTF-8 바이트를 차례로 읽어 `h = (31 × h + byte) mod 2⁶⁴`를 계산한다. `h`는 0에서 시작하는 누적값이다. 이전 문자의 영향을 남기기 위해 31을 곱하고 현재 바이트를 더한다. `mod 2⁶⁴`는 나머지만 취해 64비트 범위에 둔다는 뜻이다. 예를 들어 `Aa`는 `31 × 65 + 97 = 2112`이고, `BB`도 `31 × 66 + 66 = 2112`다. `h % 버킷 수`가 같은 키는 같은 버킷에 들어가므로, 원래 키를 비교해 두 값을 구별한다. 적재율이 0.75를 **넘을 때만** 버킷을 두 배로 늘리고 다시 배치한다.
- [이중 연결 리스트](doubly_linked_list.py): 버킷 체인과 LRU 순서에 각각 사용한다. LRU에서는 맨 앞은 가장 최근에 사용한 키, 맨 뒤는 가장 오랫동안 사용하지 않은 키다. 해시맵에서 얻은 항목에 LRU 노드 참조가 있으므로 목록을 순회하지 않고 양쪽 이웃만 바꿔 앞으로 옮긴다.
- [최소 힙](min_heap.py): `(만료 시각, 키)`를 부모가 자식보다 크지 않게 유지한다. 배열의 i번째 노드에서 부모는 `(i-1)//2`, 자식은 `2i+1`, `2i+2`다. 가장 이른 만료는 루트에 있다. 교환할 때 항목의 배열 위치도 갱신하므로 갱신·삭제 시 기존 예약을 찾아 헤매거나 남겨 두지 않는다.
- [저장소](store.py): 명령마다 단조 시계의 현재 시각을 한 번 읽고, 기한이 된 루트가 남아 있는 동안 삭제한다. 유휴 중에는 별도 스레드가 없다. 모든 삭제는 해시맵·LRU·예약·사용량을 함께 정리한다. 용량 때문에 지운 경우에만 `evicted_keys`를 더한다.
- [명령 처리](mini_redis.py): 입력을 분리하고 인자 수와 형식을 검사해 저장소를 호출한다. 예를 들어 `SET k 가`의 크기는 키 1바이트와 값 3바이트의 합이다. 개별 항목이 제한보다 크면 다른 키나 기존 값·TTL을 건드리지 않고 거부한다. 허용되면 기존 크기를 빼고 새 크기를 더한 뒤, 제한을 넘는 동안 LRU 꼬리부터 제거한다. 노드와 버킷 비용은 사용량에 넣지 않는다.

### 같은 키를 세 자료구조에서 따라가기

빈 저장소에서 아래 명령을 60초 안에 실행한다고 가정한다. 표의 순서는 최근에 사용한 키부터 적었다.

| 명령 | 최근 사용 순서 | 만료 예약 | 관찰할 점 |
| --- | --- | --- | --- |
| `SET Aa 1` | Aa | 없음 | 해시맵에 키와 값을 넣는다. |
| `SET BB 2` | BB → Aa | 없음 | 해시가 같아도 두 키는 같은 버킷에 각각 남는다. |
| `EXPIRE BB 60` | BB → Aa | BB | 최소 힙에 만료 시각을 넣고 BB 항목에 예약 위치를 연결한다. |
| `GET Aa` | Aa → BB | BB | 값 `"1"`을 돌려주고 Aa 노드를 맨 앞으로 옮긴다. |
| `CONFIG SET maxmemory 3` | Aa | 없음 | 두 키는 값까지 각각 3바이트다. 가장 오래 사용하지 않은 BB를 지우면서 만료 예약도 취소한다. |

마지막에 `TTL BB`는 키가 없으므로 `-2`다. `INFO memory`에는 사용량 3바이트와 용량 때문에 제거된 키 1개가 표시된다. [store.py](store.py)의 `delete`를 보면 키가 없어질 때 세 자료구조를 함께 정리하는 과정을 확인할 수 있다.

### 비용

n은 현재 키 수, b는 버킷 수, t는 만료 예약 수다. 아래는 문자열 길이와 응답 생성 비용을 제외한 자료구조 비용이다.

| 연산 | 시간 |
| --- | --- |
| 이중 연결 리스트 양 끝 삽입·삭제, 참조한 노드 제거·이동 | O(1) |
| 해시맵 조회·추가·삭제 | 평균 O(1), 충돌 집중 시 O(n). 추가는 확장 비용을 분산한 값이다. |
| 버킷 확장 또는 KEYS 순회 | O(b + n) |
| 최소 힙 루트 조회·크기 | O(1) |
| 힙 삽입·루트 제거·지정 예약 취소 | O(log(t + 1)), 삽입은 배열 확장 비용을 분산한 값이다. |

실제 해시 계산은 키 바이트 수에 비례한다. 저장 크기 산정은 키와 값의 바이트 수에 비례한다. 만료나 LRU로 여러 키를 지우면 각 삭제 비용이 더해진다. LRU **순서 변경**은 O(1)이지만 타이머가 있는 키를 삭제하면 힙 정리 비용도 든다. 해시 테이블과 힙 배열은 확장 후 자동으로 줄이지 않는다.

## 확장 설계

### LRU와 LFU 비교

현재 LRU는 마지막 사용 시각을 기준으로 항목을 제거한다. LFU는 사용 횟수가 적은 항목부터 제거한다. LFU로 바꾸려면 키마다 사용 횟수를 기록하고, 같은 횟수에서는 가장 오래 사용하지 않은 키를 고를 수 있다. 빈도별 목록과 최저 빈도를 관리하면 전체 키를 매번 순회하지 않지만, 오래전에 자주 쓴 키가 남는 문제는 별도로 다뤄야 한다.

### 키 10만 건의 성능을 점검하는 방법

키 길이와 분포, 조회·쓰기 비율, 만료가 한꺼번에 몰리는 조건을 나눠 처리 시간과 메모리를 측정한다. `KEYS`는 전체를 훑고 출력하므로 조회 지연과 구분하고, 버킷 확장과 만료 삭제가 몰리는 구간도 따로 본다. 부하가 크다면 키 해시로 저장소를 나눠 각 조각이 자체 해시맵·만료 목록을 관리할 수 있다. 병렬 처리는 조각별 한도와 전역 용량·사용 순서 사이의 차이를 만든다. 현재는 저장소 분할·병렬 처리·디스크 입출력을 구현하지 않았고, 10만 건 성능도 측정하지 않았다.

### 메모리 사용량 산정 기준

지금의 `used_memory`는 키와 값의 UTF-8 바이트만 더한다. 실제 프로세스 메모리와 비교하려면 노드·버킷·만료 예약 등의 비용을 별도 지표에 넣고, 크기와 항목 수가 다른 입력에서 실측값과 대조해 추정치를 보정한다. 이 추정치를 기존 용량 제한에 바로 섞으면 같은 `maxmemory`에서도 제거 시점과 `evicted_keys`가 달라지므로 현재 미션 출력은 그대로 둔다.

## 검증

```sh
python3 -B -m unittest discover -s tests -v
```

- [자료구조 검사](tests/test_structures.py): 양방향 연결, 충돌·확장, 힙의 임의 위치 삭제와 정렬 순서.
- [명령 검사](tests/test_mini_redis.py): 가짜 시계로 기한 1나노초 전과 정확한 기한, 덮어쓰기·재등록, UTF-8 메모리, LRU, OOM의 상태 보존을 확인한다.
- [REPL 검사](tests/test_repl.py): 실제 실행 파일에 입력을 보내 프롬프트·오류 복구·종료·세션 분리를 확인한다.

필수 기능만 구현했다. 실제 Redis 서버의 통신 프로토콜, 영속화, 복합 자료형, 선택 과제는 지원하지 않는다.
