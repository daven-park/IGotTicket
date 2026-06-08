package com.ticketing.backend;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = "JWT_SECRET=test-jwt-secret-key-at-least-32-bytes")
class BackendApplicationTests {

	@Test
	void contextLoads() {
	}

}
