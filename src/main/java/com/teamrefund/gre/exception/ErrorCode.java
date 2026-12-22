package com.teamrefund.gre.exception;

import lombok.Getter;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;

@Getter
@RequiredArgsConstructor
public enum ErrorCode {
  POLICY_SEARCH_FAILED(HttpStatus.BAD_GATEWAY, "정책 검색을 완료하지 못했습니다.");

  private final HttpStatus status;
  private final String message;

  public String getCode() {
    return name();
  }
}
