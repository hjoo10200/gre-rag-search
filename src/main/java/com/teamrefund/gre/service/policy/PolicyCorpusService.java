package com.teamrefund.gre.service.policy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.jsoup.Jsoup;
import org.springframework.core.io.FileSystemResource;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class PolicyCorpusService {
  private final PolicyIngestionService ingestionService;

  public void ingest(Path directory, int chunkSize, int minChunkSizeChars) throws IOException {
    List<Path> files;
    try (var paths = Files.list(directory)) {
      files =
          paths.filter(path -> path.getFileName().toString().endsWith(".html")).sorted().toList();
    }
    if (files.isEmpty()) {
      throw new IllegalArgumentException("정책 HTML 파일을 찾을 수 없습니다: " + directory);
    }

    for (Path file : files) {
      var html = Jsoup.parse(file.toFile(), "UTF-8");
      String selector = PolicyIngestionService.DEFAULT_SELECTOR;
      if (html.select(selector).isEmpty()) {
        selector = "main";
      }
      String title = html.title();
      String url = html.select("link[rel=canonical]").attr("href");
      switch (file.getFileName().toString()) {
        case "money-back-guarantee.html" -> {
          title = "eBay Money Back Guarantee policy";
          url = "https://www.ebay.com/help/policies/ebay/ebay?id=4210";
        }
        case "order-cancellation.html" -> {
          title = "Order cancellation policy";
          url =
              "https://www.ebay.com/help/member-behavior-policies/policies/order-cancellation?id=5290";
        }
        case "Selling practices policy _ eBay.html" ->
            url = "https://www.ebay.com/help/Policy/-/Selling_practices_policy?id=4346";
      }
      if (title.isBlank()
          || !url.startsWith("https://")
          || html.select(selector).text().isBlank()) {
        throw new IllegalArgumentException("정책 본문 또는 출처를 확인할 수 없습니다: " + file);
      }
      ingestionService.ingestPolicyFromHtml(
          title,
          "ebay.com",
          new FileSystemResource(file),
          url,
          selector,
          chunkSize,
          minChunkSizeChars);
    }
  }
}
