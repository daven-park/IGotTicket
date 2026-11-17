# 백엔드 코딩 컨벤션

> 모든 백엔드 코드는 이 규칙을 기준으로 작성하고 리뷰한다.

---

## 1. Entity

```java
@Entity
@Table(name = "테이블명")          // snake_case 복수형
@NoArgsConstructor(access = AccessLevel.PROTECTED)  // JPA 필수, 외부 직접 생성 차단
@Getter                            // Setter 사용 금지
public class Foo {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;               // BigInteger 사용 금지, Long 사용

    // 일반 컬럼
    @Column(nullable = false, length = 100)
    private String bar;

    // Enum 컬럼
    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private FooStatus status;      // columnDefinition에 SQL 예약어 사용 금지

    // 날짜
    @CreationTimestamp
    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt;   // 카멜케이스 (JPA가 snake_case로 자동 변환)

    @UpdateTimestamp
    @Column(nullable = false)
    private LocalDateTime updatedAt;

    // 생성자 (Builder 전용, id 제외)
    @Builder
    public Foo(String bar, FooStatus status) {
        this.bar = bar;
        this.status = status != null ? status : FooStatus.DEFAULT;
    }

    // 상태 변경 메서드 (setter 대신 의미 있는 메서드명 사용)
    public void changeStatus(FooStatus status) {
        this.status = status;
    }
}
```

**규칙 요약**
- `id` 타입: `Long`
- Lombok: `@Getter` + `@NoArgsConstructor(PROTECTED)` + `@Builder`
- Setter 금지 → 상태 변경은 도메인 메서드로
- Enum: `@Enumerated(EnumType.STRING)`, `columnDefinition` 사용 금지
- 날짜: `@CreationTimestamp` / `@UpdateTimestamp` 자동 관리
- 필드명: 카멜케이스 (DB 컬럼은 JPA가 snake_case 변환)

---

## 2. Enum

```java
public enum FooStatus {
    ACTIVE,     // 전부 대문자
    INACTIVE,
    DELETED
}
```

**규칙 요약**
- 상수명: 전부 대문자 (`USER`, `ADMIN`, `ACTIVE`)
- Entity와 같은 패키지 내 위치

---

## 3. Repository

```java
@Repository
public interface FooRepository extends JpaRepository<Foo, Long> {

    // 이름 기반 쿼리
    Optional<Foo> findByEmail(String email);
    boolean existsByEmail(String email);
    List<Foo> findByStatus(FooStatus status);

    // 복잡한 쿼리는 @Query 사용
    @Query("SELECT f FROM Foo f WHERE f.status = :status AND f.createdAt >= :from")
    List<Foo> findActiveAfter(@Param("status") FooStatus status, @Param("from") LocalDateTime from);
}
```

**규칙 요약**
- `JpaRepository<Entity, Long>` 상속
- 단건 조회: `Optional` 반환
- 복잡한 조회: `@Query` JPQL 사용 (Native Query는 필요 시에만)

---

## 4. DTO

```java
// Request DTO
public record FooCreateRequest(
    @NotBlank String name,
    @Email String email
) {}

// Response DTO
public record FooResponse(
    Long id,
    String name,
    String email,
    LocalDateTime createdAt
) {
    public static FooResponse from(Foo foo) {
        return new FooResponse(foo.getId(), foo.getName(), foo.getEmail(), foo.getCreatedAt());
    }
}
```

**규칙 요약**
- Request/Response 분리
- Java `record` 사용 (불변, boilerplate 제거)
- `from(Entity)` 정적 팩토리 메서드로 변환
- Validation: `@NotBlank`, `@Email`, `@NotNull` 등 적극 활용

---

## 5. Service

```java
@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)   // 기본 읽기 전용
public class FooService {

    private final FooRepository fooRepository;

    // 조회 — readOnly 상속
    public FooResponse getFoo(Long id) {
        Foo foo = fooRepository.findById(id)
            .orElseThrow(() -> new EntityNotFoundException("Foo not found: " + id));
        return FooResponse.from(foo);
    }

    // 쓰기 — @Transactional 별도 선언
    @Transactional
    public FooResponse createFoo(FooCreateRequest request) {
        Foo foo = Foo.builder()
            .name(request.name())
            .build();
        return FooResponse.from(fooRepository.save(foo));
    }
}
```

**규칙 요약**
- `@Transactional(readOnly = true)` 클래스 레벨 기본값
- 쓰기 메서드에만 `@Transactional` 별도 선언
- 예외: `EntityNotFoundException` 또는 커스텀 예외 사용
- Entity → DTO 변환은 Service 레이어에서 처리

---

## 6. Controller

```java
@RestController
@RequestMapping("/api/v1/foos")
@RequiredArgsConstructor
public class FooController {

    private final FooService fooService;

    @GetMapping("/{id}")
    public ResponseEntity<ApiResponse<FooResponse>> getFoo(@PathVariable Long id) {
        return ResponseEntity.ok(ApiResponse.success(fooService.getFoo(id)));
    }

    @PostMapping
    public ResponseEntity<ApiResponse<FooResponse>> createFoo(
            @RequestBody @Valid FooCreateRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(ApiResponse.success(fooService.createFoo(request)));
    }
}
```

**규칙 요약**
- URL: 소문자 복수형 (`/api/v1/users`, `/api/v1/concerts`)
- 응답: 항상 `ResponseEntity<ApiResponse<T>>` 래핑
- `@Valid` 필수 (Request DTO validation 활성화)
- Service 호출만, 비즈니스 로직 금지

---

## 7. 공통 응답 형식

```java
// 모든 API 응답은 아래 형식 사용
{
    "success": true,
    "data": { ... },
    "message": null
}

// 에러 응답
{
    "success": false,
    "data": null,
    "message": "에러 메시지"
}
```

`ApiResponse<T>` 클래스는 `global/response/` 패키지에 작성.

---

## 8. 테스트 코드

> 스펙 선작성·TDD 순서·커버리지 기준은 [테스트 정책](TEST_POLICY.md)이 필수 기준이다. 이 장은 작성 방법을 다룬다.

### 레이어별 테스트 전략

| 레이어 | 테스트 종류 | 어노테이션 |
|--------|-----------|-----------|
| Repository | 슬라이스 테스트 | `@DataJpaTest` |
| Service | 단위 테스트 | `@ExtendWith(MockitoExtension.class)` |
| Controller | 슬라이스 테스트 | `@WebMvcTest` |
| 통합 | E2E 테스트 | `@SpringBootTest` |

### Repository 테스트

```java
@DataJpaTest
@ActiveProfiles("test")
class UserRepositoryTest {

    @Autowired
    private UserRepository userRepository;

    @Test
    @DisplayName("이메일로 사용자 조회 성공")
    void findByEmail_success() {
        // given
        User user = User.builder()
            .email("test@test.com")
            .password("encoded_pw")
            .name("홍길동")
            .role(UserRole.USER)
            .build();
        userRepository.save(user);

        // when
        Optional<User> result = userRepository.findByEmail("test@test.com");

        // then
        assertThat(result).isPresent();
        assertThat(result.get().getEmail()).isEqualTo("test@test.com");
    }
}
```

### Service 테스트

```java
@ExtendWith(MockitoExtension.class)
class FooServiceTest {

    @Mock
    private FooRepository fooRepository;

    @InjectMocks
    private FooService fooService;

    @Test
    @DisplayName("존재하지 않는 ID 조회 시 예외 발생")
    void getFoo_notFound_throwsException() {
        // given
        given(fooRepository.findById(999L)).willReturn(Optional.empty());

        // when & then
        assertThatThrownBy(() -> fooService.getFoo(999L))
            .isInstanceOf(EntityNotFoundException.class);
    }
}
```

### 테스트 규칙 요약
- 메서드명: `대상_상황_결과` 형식 (`findByEmail_success`, `createUser_duplicateEmail_throwsException`)
- `@DisplayName`: 한글로 의도 명확히 작성
- Given / When / Then 주석 구분
- `assertThat` (AssertJ) 사용, `assertEquals` 지양
- 테스트용 `application-test.yml` 별도 관리 (H2 인메모리 DB)

---

## 9. 패키지 구조

```
domain/{도메인}/
├── controller/     ← @RestController
├── dto/            ← Request, Response record
├── entity/         ← @Entity, Enum
├── repository/     ← JpaRepository
└── service/        ← @Service

global/
├── config/         ← Security, Redis, Swagger 설정
├── exception/      ← 커스텀 예외, GlobalExceptionHandler
├── filter/         ← JWT 필터
├── response/       ← ApiResponse<T>
└── util/           ← 공통 유틸
```
