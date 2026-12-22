package com.teamrefund.gre;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RagSearchApplication {
  public static void main(String[] args) {
    try (var context = SpringApplication.run(RagSearchApplication.class, args)) {
      // ApplicationRunner가 끝나면 CLI 실행을 종료한다.
    }
  }
}
