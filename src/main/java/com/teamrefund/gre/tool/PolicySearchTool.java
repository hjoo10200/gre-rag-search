package com.teamrefund.gre.tool;

import com.teamrefund.gre.exception.BusinessException;
import com.teamrefund.gre.exception.ErrorCode;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import lombok.extern.slf4j.Slf4j;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.document.Document;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

@Component
@Slf4j
public class PolicySearchTool {
  public static final String CHUNKS = "policyChunks";
  public static final String QUERIES = "policyQueries";
  public static final String SEARCH_COMPLETED = "policySearchCompleted";

  private final VectorStore vectorStore;
  private final double similarityThreshold;
  private final int topK;

  public PolicySearchTool(
      VectorStore vectorStore,
      @Value("${gre.policy.search.similarity-threshold}") double similarityThreshold,
      @Value("${gre.policy.search.top-k}") int topK) {
    this.vectorStore = vectorStore;
    this.similarityThreshold = similarityThreshold;
    this.topK = topK;
  }

  // ==================== 검색 진입점 · 입력 확인 → 검색 → 결과 전달 ====================

  @Tool(description = "공식 정책을 한 번 벡터 검색합니다. 핵심 정책 쟁점을 담은 검색어를 입력하세요.")
  @SuppressWarnings("unchecked")
  public List<Map<String, Object>> searchPolicy(String query, ToolContext toolContext) {
    // 검색어 기록은 실행당 한 번의 검색을 제한한다. 성공 여부는 별도로 기록한다.
    if (!StringUtils.hasText(query)) {
      throw new BusinessException(ErrorCode.POLICY_SEARCH_FAILED);
    }
    List<String> searchQueries = (List<String>) toolContext.getContext().get(QUERIES);
    if (!searchQueries.isEmpty()) {
      log.warn("추가 정책 벡터 검색 요청을 건너뜁니다");
      return List.of();
    }
    searchQueries.add(query);

    log.info("정책 벡터 검색 시작. attempt={}", searchQueries.size());
    SearchRequest searchRequest =
        SearchRequest.builder()
            .query(query)
            .filterExpression(new FilterExpressionBuilder().eq("platform", "EBAY").build())
            .similarityThreshold(similarityThreshold)
            .topK(topK)
            .build();
    List<Document> matchedChunks = vectorStore.similaritySearch(searchRequest);

    // 새 고유 청크를 에이전트가 검증할 목록과 모델에 전달할 응답에 함께 담는다.
    List<Document> retrievedChunks = (List<Document>) toolContext.getContext().get(CHUNKS);
    Set<String> retrievedChunkIds = new HashSet<>();
    for (Document chunk : retrievedChunks) {
      retrievedChunkIds.add(chunk.getId());
    }

    List<Map<String, Object>> toolResults = new ArrayList<>();
    for (Document chunk : matchedChunks) {
      if (retrievedChunkIds.add(chunk.getId())) {
        retrievedChunks.add(chunk);
        toolResults.add(
            Map.of(
                "chunkId", "C" + retrievedChunks.size(),
                "text", chunk.getText(),
                "metadata", chunk.getMetadata()));
      }
    }

    // 결과가 0건이어도 정상 반환했을 때만 완료로 표시한다.
    PolicySearchState searchCompleted =
        (PolicySearchState) toolContext.getContext().get(SEARCH_COMPLETED);
    searchCompleted.setCompleted(true);
    log.info(
        "정책 벡터 검색 완료. attempt={}, matchedCount={}, newCount={}, uniqueCount={}",
        searchQueries.size(),
        matchedChunks.size(),
        toolResults.size(),
        retrievedChunks.size());
    return toolResults;
  }
}
