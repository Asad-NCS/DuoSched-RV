.PHONY: test
test:
	mkdir -p build
	$(CC) -std=c11 -Wall -Wextra -Werror tests/policy.c -o build/policy
	./build/policy
	python3 -m unittest discover -s tests
