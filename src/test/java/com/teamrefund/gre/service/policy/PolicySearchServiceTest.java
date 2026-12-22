package com.teamrefund.gre.service.policy;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import com.teamrefund.gre.tool.PolicySearchTool;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

class PolicySearchServiceTest {
  @Test
  void delegatesSearchToGreToolAndPreservesRankAndUniqueChunks() {
    VectorStore store = mock(VectorStore.class);
    var first = Document.builder().id("first").text("first policy").score(0.9).build();
    var second = Document.builder().id("second").text("second policy").score(0.8).build();
    when(store.similaritySearch(any(SearchRequest.class)))
        .thenReturn(List.of(first, first, second));
    var service = new PolicySearchService(new PolicySearchTool(store, 0.2, 5));

    assertEquals(List.of(first, second), service.search("return policy"));
    assertEquals(List.of(first, second), service.search("missing delivery"));

    var requests = ArgumentCaptor.forClass(SearchRequest.class);
    verify(store, times(2)).similaritySearch(requests.capture());
    var firstRequest = requests.getAllValues().getFirst();
    assertEquals("return policy", firstRequest.getQuery());
    assertEquals(5, firstRequest.getTopK());
    assertEquals(0.2, firstRequest.getSimilarityThreshold());
    assertEquals(
        new FilterExpressionBuilder().eq("platform", "EBAY").build(),
        firstRequest.getFilterExpression());
    assertEquals("missing delivery", requests.getAllValues().getLast().getQuery());
  }

  @Test
  void allowsAnEmptySearchResult() {
    VectorStore store = mock(VectorStore.class);
    when(store.similaritySearch(any(SearchRequest.class))).thenReturn(List.of());
    var service = new PolicySearchService(new PolicySearchTool(store, 0.0, 5));
    assertTrue(service.search("unknown policy").isEmpty());
  }
}
