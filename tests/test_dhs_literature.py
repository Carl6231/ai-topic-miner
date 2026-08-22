from topic_miner.dhs_literature import (
    normalize_doi,
    parse_pubmed_xml,
    title_similarity,
)


def test_pubmed_parser_uses_article_id_list_not_reference_doi() -> None:
    xml = """
    <PubmedArticleSet>
      <PubmedArticle>
        <MedlineCitation>
          <PMID>123</PMID>
          <Article>
            <Journal>
              <JournalIssue><PubDate><Year>2024</Year></PubDate></JournalIssue>
              <Title>Journal of Tests</Title>
            </Journal>
            <ArticleTitle>Primary article title</ArticleTitle>
            <Abstract><AbstractText Label="METHODS">Study methods.</AbstractText></Abstract>
            <AuthorList><Author><LastName>Li</LastName><Initials>Z</Initials></Author></AuthorList>
            <PublicationTypeList>
              <PublicationType>Journal Article</PublicationType>
            </PublicationTypeList>
          </Article>
          <CommentsCorrectionsList>
            <CommentsCorrections>
              <RefSource>Reference DOI 10.9999/wrong</RefSource>
            </CommentsCorrections>
          </CommentsCorrectionsList>
        </MedlineCitation>
        <PubmedData>
          <ArticleIdList>
            <ArticleId IdType="pubmed">123</ArticleId>
            <ArticleId IdType="doi">10.1000/right</ArticleId>
            <ArticleId IdType="pmc">PMC123</ArticleId>
          </ArticleIdList>
        </PubmedData>
      </PubmedArticle>
    </PubmedArticleSet>
    """
    record = parse_pubmed_xml(xml)[0]
    assert record.doi == "10.1000/right"
    assert record.pmcid == "PMC123"
    assert record.year == 2024
    assert record.authors == "Li Z"
    assert record.abstract == "METHODS: Study methods."


def test_normalization_and_title_similarity() -> None:
    assert normalize_doi("https://doi.org/10.1000/ABC. ") == "10.1000/abc"
    assert title_similarity(
        "Child diarrhoea: a multi-country analysis",
        "Child diarrhoea — A multi country analysis",
    ) > 0.95


def test_pubmed_parser_includes_book_chapters() -> None:
    xml = """
    <PubmedArticleSet>
      <PubmedBookArticle>
        <BookDocument>
          <PMID>456</PMID>
          <Book>
            <BookTitle>Research Handbook</BookTitle>
            <PubDate><Year>2020</Year></PubDate>
          </Book>
          <ArticleTitle>Child Health</ArticleTitle>
          <AuthorList Type="authors">
            <Author><LastName>Li</LastName><Initials>Z</Initials></Author>
          </AuthorList>
          <PublicationType>Review</PublicationType>
          <Abstract><AbstractText>Chapter abstract.</AbstractText></Abstract>
        </BookDocument>
      </PubmedBookArticle>
    </PubmedArticleSet>
    """
    record = parse_pubmed_xml(xml)[0]
    assert record.pmid == "456"
    assert record.title == "Child Health"
    assert record.journal == "Research Handbook"
    assert record.year == 2020
