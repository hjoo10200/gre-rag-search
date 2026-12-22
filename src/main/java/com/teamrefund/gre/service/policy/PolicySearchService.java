package com.teamrefund.gre.service.policy;

import com.teamrefund.gre.tool.PolicySearchState;
import com.teamrefund.gre.tool.PolicySearchTool;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.document.Document;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class PolicySearchService {
  private final PolicySearchTool searchTool;

  public List<Document> search(String query) {
    List<Document> chunks = new ArrayList<>();
    var state = new PolicySearchState();
    var context =
        new ToolContext(
            Map.of(
                PolicySearchTool.CHUNKS, chunks,
                PolicySearchTool.QUERIES, new ArrayList<String>(),
                PolicySearchTool.SEARCH_COMPLETED, state));
    searchTool.searchPolicy(query, context);
    if (!state.isCompleted()) {
      throw new IllegalStateException("정책 검색이 완료되지 않았습니다.");
    }
    return chunks;
  }
}
