%------------------------------------------------------------------------------%
%
%   Classe LaTeX para formatar relatórios de IC
%
%   Edite este arquivo apenas se tiver certeza do que está fazendo!
%
% Luis Alberto D'Afonseca
% luis.dafonseca@gmail.com
%
%------------------------------------------------------------------------------%
%
% Esta classe herda as seguintes opções da classe base
%    - draft   - Produz uma versão de rascunho
%    - fleqn   - Alinha as equações a esquerda
%
%------------------------------------------------------------------------------%

\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{ic-relatorio}[0000/00/00 CEFET-MG Report LaTeX Class]

% Package Options
%------------------------------------------------------------------------------%

% Add extra functionalities
\RequirePackage{etoolbox}
\RequirePackage{xparse}

% Default options
\newcommand*{\@DefUniv}{}
\newtoggle{@SHORT}

\newcommand*{\@TEXTMODE}{final}
\newcommand*{\@EQNALINEMENT}{}

% Text formatting options
\DeclareOption{short}{\toggletrue{@SHORT}}
\DeclareOption{draft}{\renewcommand*{\@TEXTMODE}    {draft}}
\DeclareOption{fleqn}{\renewcommand*{\@EQNALINEMENT}{fleqn}}

\DeclareOption*
{
  \PackageWarning{profmat-cefet}{Unknown ‘\CurrentOption’}
}

\ProcessOptions\relax

% Load base class: book
\LoadClass[12pt,a4paper,onecolumn,notitlepage,oneside,openany,\@TEXTMODE,\@EQNALINEMENT]{book}

% Packages to pt_BR localization
%------------------------------------------------------------------------------%

\RequirePackage[utf8]{inputenc}
\RequirePackage[brazil,english]{babel}
\RequirePackage{indentfirst}
\RequirePackage{icomma}
\RequirePackage{csquotes}

% Packages to add fonts and fix typesetting
%------------------------------------------------------------------------------%

\RequirePackage{cmap}
\RequirePackage[T1]{fontenc}
\RequirePackage{lmodern}
\RequirePackage[final]{microtype}

\raggedbottom

% Add bibliography to table of contents
\RequirePackage[nottoc,notlot,notlof]{tocbibind}

% Adjust line spacings
%------------------------------------------------------------------------------%

% Line spacing control
\RequirePackage[nodisplayskipstretch]{setspace}

% Sets line spacing for preambule
\setstretch{1.0}

\usepackage{enumitem}
\setlist{nosep}

% To add images
%------------------------------------------------------------------------------%

\RequirePackage{tikz}

% Add images
\RequirePackage{graphicx}

% To improve floats positioning
\def\fps@figure{htbp}
\def\fps@table{htbp}
\setcounter{topnumber}{4}
\setcounter{bottomnumber}{4}
\setcounter{totalnumber}{10}
\renewcommand{\textfraction}{0.15}
\renewcommand{\topfraction}{0.85}
\renewcommand{\bottomfraction}{0.70}
\renewcommand{\floatpagefraction}{0.66}

\setcounter   {dbltopnumber}           {2}
\renewcommand*{\dbltopfraction}        {1}
\renewcommand*{\dblfloatpagefraction}{0.9}

% Caption configuration options
\RequirePackage[
  width=0.96\linewidth,
  justification=centerlast,
  labelfont=bf]{caption}

% Force floats to be on the original section
\RequirePackage[below]{placeins}

% Configurations and packages
%------------------------------------------------------------------------------%

% Allow margin adjustment
\RequirePackage{changepage}

% Allow inclusion of pdf pages on final document
\RequirePackage{pdfpages}

% Allow to comment parts of text
\RequirePackage{comment}

% Allow absolute positioning of elements on a page
\RequirePackage[absolute]{textpos}

% More options to table configuration
\RequirePackage{array}

% Page Geometry
%------------------------------------------------------------------------------%

% Margin adjustment
\RequirePackage[a4paper,margin=25mm,top=30mm,bottom=20mm]{geometry}

% Text formatting
%------------------------------------------------------------------------------%

\setlength{\parindent}{1.25cm}

% Section numbering level
\setcounter{secnumdepth}{2}
\setcounter{tocdepth}{2}

% Chapter title configuration
\RequirePackage[bf,rm,compact,raggedright]{titlesec}
\font\bigrm = cmr10 at 35pt
\titleformat{\chapter}[hang]
            {\normalfont\huge\raggedright\setstretch{1.1}}
            {\textbf{\bigrm{\thechapter}}}
            {.7em}
            {\bfseries}
            [{\vspace{-5mm}\hrulefill\\[.8ex]}]
\titlespacing{\chapter}{0cm}{0.5cm}{1.5cm}

% Bug fix for titlesec version 2.10.1
% https://bugs.launchpad.net/ubuntu/+source/texlive-extra/+bug/1574052
\@ifpackagelater{titlesec}{2016/03/21}{}
{
  \patchcmd{\ttlh@hang}{\parindent\z@}{\parindent\z@\leavevmode}{}{}
  \patchcmd{\ttlh@hang}{\noindent}{}{}{}
}

% Page header configuration
\RequirePackage{fancyhdr}
\renewcommand*{\chaptermark}[1]{\markboth{\thechapter.\ #1}{} }
\renewcommand*{\sectionmark}[1]{\markright{\thesection\ #1}}
\lhead[\fancyplain{}{\bfseries\thepage}]
      {\fancyplain{}{\small\slshape\bfseries{\nouppercase{\leftmark}}}}
\rhead[\fancyplain{}{\small\slshape\bfseries{\nouppercase{\rightmark}}}]
      {\fancyplain{}{\bfseries\thepage}}
\cfoot[\fancyplain{\bfseries\thepage}{}]
      {\fancyplain{\bfseries\thepage}{}}
\renewcommand*{\headrulewidth}{0.3pt}

\setlength{\headheight}{15pt}

% Appendix and annex parts
%------------------------------------------------------------------------------%

\renewcommand{\appendix}%
{%
\renewcommand{\chaptername}{Appendix}
\renewcommand{\thechapter}{\Alph{chapter}}
%
\titleformat{\chapter}[display]
            {\normalfont\huge\raggedright\setstretch{1.1}}
            {\textbf{Appendix \thechapter}}
            {0pt}
            {\bfseries}
            [{\vspace{-5mm}\hrulefill\\[.8ex]}]
%
\addtocontents{toc}{\protect{\par\vspace{\baselineskip}\noindent{\textbf{Appendices}}\par}}
\setcounter{chapter}{0}
}

\newcommand{\annex}%
{%
\titleformat{\chapter}[display]
            {\normalfont\huge\raggedright\setstretch{1.1}}
            {\textbf{Anexo \thechapter}}
            {0pt}
            {\bfseries}
            [{\vspace{-5mm}\hrulefill\\[.8ex]}]
%
\addtocontents{toc}{\protect{\par\vspace{\baselineskip}\noindent{\textbf{Anexos}}\par}}
\setcounter{chapter}{0}
\setcounter{section}{0}
%
\renewcommand{\chaptername}{Annex}
\renewcommand{\thechapter}{\Roman{chapter}}
\renewcommand{\theHchapter}{annex.\thechapter}
}

% To create Hyperlinks on pdf file
%------------------------------------------------------------------------------%

% Create hyperlinks and set nice colors
\RequirePackage[colorlinks=true,
                linktocpage=true,
                linkcolor=blue,
                urlcolor=blue,
                hypertexnames=false,
                citecolor=blue]{hyperref}

\urlstyle{sf}

% Redefining quote and quotation to format text to italic
%------------------------------------------------------------------------------%

\renewenvironment{quote}
{%
  \setlength{\parindent}{0pt}%
  \begin{adjustwidth}{4cm}{0pt}%
    \begin{small}%
}
{%
    \end{small}%
  \end{adjustwidth}%
}

\renewenvironment{quotation}
{%
  \setlength{\parindent}{0pt}%
  \begin{adjustwidth}{4cm}{0pt}%
    \begin{small}%
    \setlength{\parskip}{0.5\baselineskip}%
}
{%
    \end{small}%
  \end{adjustwidth}%
}

%------------------------------------------------------------------------------%
%------------------------------------------------------------------------------%
%------------------------------------------------------------------------------%
%
%                       University Dependent Contend
%
%------------------------------------------------------------------------------%
%------------------------------------------------------------------------------%
%------------------------------------------------------------------------------%

\newcommand*{\TheUNI}       {UFCIMG}
\newcommand*{\ThePlace}     {Belo Horizonte}
\newcommand*{\TheUniversity}{Federal University of Science and Innovation of Minas Gerais}

\newcommand{\@DrawUNILogo}
{
  \includegraphics[width=6cm]{assets/logo_ufcimg_simplificada.png}
}

%------------------------------------------------------------------------------%

% Defines university place
\newcommand*{\@Place}
{
  \null
  \vfill
  \begin{center}
    \textsc{\ThePlace \\ \@date}
  \end{center}
}
% Dissertation Title
%------------------------------------------------------------------------------%

\newcommand*{\@TheTitle}{Título da Dissertação}
\newcommand*{\@TheTITLE}{TÍTULO DA DISSERTAÇÃO}

\renewcommand*{\title}[1]{\renewcommand*{\@TheTitle}{{#1}}\renewcommand*{\@TheTITLE}{\MakeUppercase{#1}}}

% Dissertation Author
%------------------------------------------------------------------------------%

\newcommand*{\@AuthorTitle}{Author}
\newcommand*{\@TheAuthor}  {Author not specified}

\newcommand*{\autor}[1]
{
  \renewcommand*{\@AuthorTitle}{Author}
  \renewcommand*{\@TheAuthor}{{#1}}
}
\newcommand*{\autora}[1]
{
  \renewcommand*{\@AuthorTitle}{Author}
  \renewcommand*{\@TheAuthor}{{#1}}
}

\renewcommand{\author}[1]{\autor{#1}}

% Adiviser
%------------------------------------------------------------------------------%

\newcommand*{\@AdviserTitle}{Supervisor}
\newcommand*{\@TheAdviser}{}

\newcommand*{\supervisor}[1]{%
  \renewcommand*{\@TheAdviser}{#1}%
  \renewcommand*{\@AdviserTitle}{Supervisor}%
}

% Co-Adviser
%------------------------------------------------------------------------------%

\newtoggle{@COADV}
\togglefalse{@COADV}

\newcommand*{\@cosupervising}[2]%
{%
  \toggletrue{@COADV}
  \newcommand*{\@CoadviserDeclaration}{{#1}\\{#2}}
}

\newcommand{\cosupervisor} [1]{\@cosupervising{Co-Supervisor}{#1}}
\newcommand{\cosupervisors}[1]{\@cosupervising{Co-Supervisors}{#1}}

% Dissertation preamble
%------------------------------------------------------------------------------%

% Make Title page
%------------------------------------------------------------------%
\newcommand*{\MakeTitlePage}
{{%
  \hyphenpenalty   10000
  \exhyphenpenalty 10000
  \begin{center}
    % Instituição
    \textsc{\TheUniversity \\[1mm] Research Report} \\[9mm]
    \@DrawUNILogo
    % Título
    \vspace{20mm}
    \begin{spacing}{2}
      \textsc{\LARGE\@TheTitle}
    \end{spacing}
  \end{center}
  \begin{textblock*}{0.7\linewidth}(70mm,165mm)
    % Author
    \noindent\hspace{-0.06\linewidth}\@AuthorTitle \\
    \@TheAuthor\par\vspace{\baselineskip}
    % Orientação
    \ifdefempty{\@TheAdviser}{}{\noindent\hspace{-0.06\linewidth}\@AdviserTitle\\
    \@TheAdviser\par\vspace{\baselineskip}}
    \iftoggle{@COADV}{
      \noindent\hspace{-0.06\linewidth}\@CoadviserDeclaration\par\vspace{\baselineskip}
    }{}
  \end{textblock*}
  \@Place
}}

%------------------------------------------------------------------------------%
\newenvironment{Resumo}
{
  \chapter*{Resumo}
  \markboth{Resumo}{Resumo}
  \noindent\trivlist\item\ignorespaces
}
{
  \endtrivlist
}

\newenvironment{Abstract}
{
  \chapter*{Abstract}
  \markboth{Abstract}{Abstract}
  \begin{otherlanguage}{english}
  \noindent\trivlist\item\ignorespaces
}
{
  \endtrivlist
  \end{otherlanguage}
}

\newcommand*{\PalavrasChave}{\par\vspace{\baselineskip}\noindent Palavras-chave: }
\newcommand*{\Keywords}     {\par\vspace{\baselineskip}\noindent Keywords: }

%------------------------------------------------------------------------------%
%------------------------------------------------------------------------------%
%------------------------------------------------------------------------------%
%
%                End of University Dependent Contend
%
%------------------------------------------------------------------------------%
%------------------------------------------------------------------------------%
%------------------------------------------------------------------------------%

% Make Preamble
%------------------------------------------------------------------------------%
\AtBeginDocument
{%
  \pagestyle{empty}%
  \assignpagestyle{\chapter}{empty}%
  \MakeTitlePage%
  \clearpage%
}

% Closes the preamble
%------------------------------------------------------------------------------%

\let\OriginalTableOfContents\tableofcontents

\renewcommand*{\tableofcontents}
{
  \clearpage
  \OriginalTableOfContents
  \@openrighttrue
  \clearpage
  \pagestyle{fancyplain}
  \assignpagestyle{\chapter}{plain}
  \setstretch{1.15}
}

% Bibligraphy using biblatex
%------------------------------------------------------------------------------%

\RequirePackage[backend=biber,%
                ittitles,%
                giveninits=true,%
                justify,%
                indent,%
                scbib,%
                repeatfields,%
                comp,%
                noslsn,%
                natbib=true,%
                style=abnt-numeric]{biblatex}

\AtEveryCite{%
  \let\parentext=\parentexttrack%
  \let\bibopenparen=\bibopenbracket%
  \let\bibcloseparen=\bibclosebracket}

\renewcommand*{\bibfont}{\small}
\appto{\bibsetup}{\sloppy}

\let\oldprintbibliography\printbibliography

\renewcommand{\printbibliography}{
\begingroup
  \setstretch{0.9}
  \oldprintbibliography[title=References,heading=bibintoc]
\endgroup
}

\AtBeginBibliography{\vspace{-2\baselineskip}}

\renewcommand{\textcite}[2][]{\citeauthor{#2} \cite[#1]{#2}}

% Commands to add figures source
%------------------------------------------------------------------------------%
\newcommand{\fonte}    [1]{\par\noindent Fonte: #1}
\newcommand{\fonteCite}[2]{\par\noindent Fonte: #1 \cite{#2}.}
\newcommand{\fonteUrl} [1]{\par\noindent Fonte: \url{#1}.}
\newcommand{\fonteAutor}  {\par\noindent Fonte: Próprio autor.}

%------------------------------------------------------------------------------%
\endinput
%------------------------------------------------------------------------------%
