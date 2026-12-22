package com.teamrefund.gre.tool;

import lombok.Data;

/** 에이전트와 검색 툴이 한 번의 실행에서 공유하는 검색 완료 상태이다. */
@Data
public class PolicySearchState {
  private boolean completed;
}
