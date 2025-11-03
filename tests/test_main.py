def test_main_output(capsys):
    # Import and run the main function directly
    from src.main import main

    # Capture the output
    main()
    captured = capsys.readouterr()
    assert captured.out.strip() == "Hello from project-template!"
